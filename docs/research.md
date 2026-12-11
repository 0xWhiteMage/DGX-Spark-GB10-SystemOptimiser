# Research notes: DGX Spark / GB10 system tuning

Research date: 2026-12-11

These notes explain why the utility makes each choice. Evidence is separated into:

- **NVIDIA documentation**: official DGX Spark documentation.
- **Community measurement**: reproducible-looking measurements or root-cause analysis posted by owners, but not necessarily confirmed by NVIDIA.
- **Inference**: maintainer interpretation or conservative design choice.

None of this is a substitute for NVIDIA support or OEM guidance.

## Executive summary

| Area | Evidence | Utility decision | Important caveat |
| --- | --- | --- | --- |
| RTC write / clock latch | Detailed community root-cause analysis | Replace timesyncd with chrony and disable `rtcsync` | Not vendor-confirmed; does not clear an already-latched embedded controller |
| CPU clock ceiling | Community measurements and GB10 P/E-core topology | Default P-core cap 3000 MHz with `schedutil`; E-cores untouched; `uncapped`/`reset` restore paths | CPU-heavy work can slow; below 2808 MHz hot threads can migrate to E-cores |
| GPU clock ceiling | Multiple independent community measurements | Default cap 2200 MHz, persistent across boot; `uncapped`/`reset` restore paths | Costs some compute-bound prefill; use 1800-2000 MHz for maximum efficiency or `uncapped` for maximum throughput |
| Unified-memory pressure | NVIDIA confirms UMA architecture; community shows accounting gaps | Conservative memory watermarks, watermark boost disabled, plus earlyoom | Watermarks reserve memory; earlyoom can be blind to some NVIDIA driver allocations |
| Model-load storage behavior | Multiple community benchmarks | Raise read-ahead on the root disk | Read-ahead does not fix slow mmap fault behavior; model disk may not be the root disk |
| Display memory reservation | NVIDIA UEFI documentation plus production-cluster measurements | Request 0.5 GB for headless setup or Auto when keeping the desktop; skip firmware without the EFI variables | Applies only at next boot; older/OEM firmware may not expose the variables |
| Headless boot | Community measurements, low technical risk when desired | Explicit interactive/TUI choice using `multi-user.target` | Do not purge desktop packages; display access will not return until the target is changed back |
| Idle services | Community operational experience | Conservative service modes, with dashboard as an explicit choice | DGX Dashboard is NVIDIA's preferred update interface |
| Service protection | `gb10-hardening` and production operators | Opt-in `protect` drop-ins for SSH, journald, and user.slice | Costs protection floors only while those cgroups use memory; not part of `setup` |
| Driver coherent-memory mode | Reproducible NVIDIA-forum root cause | Opt-in `driver --coherent-mode numa`; default stays `driver` | Requires reboot/initramfs regeneration; NVIDIA guidance depends on workload type |
| CPPC frequency delivery | DGX OS 7.5 bug reports and 7.6 fix | Report `auto_sel_mode`; opt-in `cppc` repair only when the kernel exposes it and reports `N` | Kernel 6.17 does not expose the knob; update DGX OS instead |
| Fan/EC safety | EC 3.13.7 reports and fan-control project | Warn before headless; block only if a loaded fan module has no daemon | No fan-curve patching is installed by this utility |
| Firmware | NVIDIA documentation | Explicit `firmware` command only | Founders Edition guidance does not necessarily apply to partner GB10 systems |
| CLI/TUI behavior | Established CLI guidelines | Interactive TUI by default, plain-prompt fallback, complete noninteractive flags | Prompts are never the only way to automate a decision |

## 1. EFI RTC writes and the GB10 clock latch

### What is being prevented

A December 2026 NVIDIA developer forum thread presents a detailed root-cause analysis for GB10 systems becoming stuck at roughly 500-850 MHz with very low power draw and no ordinary throttle reason. According to that analysis:

1. When Linux considers the system clock synchronized, the kernel copies system time into the hardware RTC shortly after the first NTP synchronization and then periodically (reported as every 11 minutes).
2. On GB10, this write reaches the embedded controller through UEFI runtime services.
3. Fan, thermal, and power-management traffic uses embedded-controller mailbox machinery as well.
4. The post argues that these paths are not serialized, so an unlucky overlap can stop the controller publishing power-limit information.
5. Because the embedded controller remains powered across a warm reboot, the state can survive reboot and clear only after AC power is removed.

This is **community root-cause analysis**, not a statement in NVIDIA's official documentation. It is nevertheless specific, testable, and consistent with the failure signature described by multiple owners.

### Why chrony without `rtcsync`

The kernel performs the automatic RTC write only while the kernel NTP status flag `STA_UNSYNC` is clear. `systemd-timesyncd` clears it and offers no equivalent opt-out. chrony's `rtcsync` directive also synchronizes the kernel state in a way that permits the write. Removing or commenting `rtcsync` keeps system time synchronized through NTP while leaving `STA_UNSYNC` set, so the periodic write is not armed.

The utility therefore:

```bash
apt-get install chrony
# comments rtcsync in /etc/chrony/chrony.conf
systemctl disable --now systemd-timesyncd.service
systemctl enable --now chrony
systemctl restart chrony
```

Verification after network time synchronization:

```bash
chronyc tracking | grep 'Leap status'   # expect: Normal
```

and the kernel status check from the forum thread:

```bash
python3 - <<'PY'
import ctypes
b = ctypes.create_string_buffer(256)
ctypes.CDLL(None).adjtimex(b)
status = int.from_bytes(b.raw[40:44], "little")
print(f"status=0x{status:x} STA_UNSYNC={bool(status & 0x40)}")
PY
```

For the workaround, `STA_UNSYNC=True` is the desired state. Check only after chrony reports normal synchronization; the flag can be set at boot before time synchronization has happened.

### Recovery caveat

This workaround is preventive. If the machine is already latched at low clocks, software cannot be relied on to clear the embedded-controller state. The reported recovery is:

1. Shut down.
2. Remove AC power for one to five minutes.
3. Power on.
4. Apply the time-sync workaround before the next RTC write can occur.

### Trade-off

The hardware clock is no longer continually corrected from Linux while the machine runs. It remains readable at boot, and chrony still corrects the Linux system clock from NTP. For a server-like appliance with network time access, that is generally preferable to risking the reported EC interaction, but NVIDIA has not yet published this as an official requirement.

Sources:

- [NVIDIA forum: stuck GPU clock traced to a clock write in the EC mailbox](https://forums.developer.nvidia.com/t/stuck-gpu-clock-on-gb10-500-850-mhz-traced-to-a-clock-write-in-the-ec-mailbox-workaround-and-firmware-request/391208)
- [kindling-spark-os issue requesting that automatic kernel RTC writes be stopped](https://github.com/kindlingai/kindling-spark-os/issues/12)
- [spark-ds41f PR implementing a doctor warning and time-sync script](https://github.com/christopherowen/spark-ds41f/pull/1364)

## 2. GPU clock ceiling

### What is controllable on GB10

Community testing reports that GB10 does not expose conventional discrete-GPU power-limit or fan-control knobs through `nvidia-smi`; those fields can report `[N/A]`. The graphics clock lock still works:

```bash
nvidia-smi -lgc 0,2200   # cap at 2200 MHz without imposing a meaningful minimum
nvidia-smi -rgc          # reset the lock
```

The first value is a minimum clock. `0,2200` follows the project's balanced-performance recipe and avoids forcing high idle clocks. Some owners use `300,2200`; the practical difference is mainly whether a low floor is imposed.

### Why 2200 MHz is the default

The project default follows the maintainer's recommended balance of throughput, power, and heat: 2200 MHz. Controlled two-node vLLM measurements at 2200 MHz reported:

| Configuration | Peak temperature | Mean GPU power | Decode throughput | Cold 35k prefill |
| --- | ---: | ---: | ---: | ---: |
| Stock | 90 °C | 63.1 W | 73.3 tok/s | 17.96 s |
| 2200 MHz cap | 78 °C | 40.1 W | 72.5 tok/s | 18.66 s |

In that test, decode was memory-bandwidth-bound and changed little, while compute-bound prefill became about 4% slower. A broader community synthesis found similar results: 2100-2200 MHz often removes most thermal throttling and reduces power substantially, with small single-stream decode cost but measurable prefill/compute cost. A newer NVIDIA forum optimization thread reports that 1800 MHz is the top of the GPU energy sweet spot: decode remains near stock in memory-bandwidth-bound serving, while wall power and watt-hours per token improve further. Because compute-bound prefill still scales with clock, the utility treats 1800-2000 MHz as maximum-efficiency options rather than the default; operators optimizing diffusion, video, long-context prefill, or other compute-heavy work can tune upward, use `uncapped`, or benchmark their own workload.

Important context:

- Stock sustained clocks are often around 2.4-2.46 GHz because the system is power/thermal limited; the 3003 MHz maximum in `nvidia-smi` is not the sustained operating point.
- Results depend on concurrency, model architecture, engine, context length, ambient temperature, and chassis airflow.
- Decode-only benchmarks can make a cap look free when it is not free for long-context prefill, diffusion, video, or other compute-heavy work.
- GPU rail power from `nvidia-smi` is not total wall power.

### Why a systemd unit

`nvidia-smi -lgc` applies immediately but is not a persistent boot-time configuration. The utility applies it immediately and installs `dgxgb10-gpu-clock-cap.service` so the setting is reapplied at boot. Rollback disables the unit and runs `nvidia-smi -rgc`.

Sources:

- [agjs/gb10-clock-cap](https://github.com/agjs/gb10-clock-cap)
- [GB10 inference wiki: clocks, thermals, and power](https://github.com/sovereignbrah/gb10-inference-wiki/blob/main/13-clocks-thermal-power.md)
- [GB10 thermal toolkit](https://github.com/maci0/gb10-thermal-toolkit)
- [al-engr: DGX Spark — How We Run Them](https://al-engr.com/dgx-spark-how-we-run-them.html)
- [Why GB10 runs hot under sustained load](https://thermal.zctechnologies.org/why-gb10-runs-hot.html)

## 3. CPU P-core cap and topology-aware frequency control

GB10 uses heterogeneous Arm cores: Cortex-X925 performance cores and Cortex-A725 efficiency cores. Community testing and cpufreq inspection report that X925 policies can reach roughly 3.9 GHz while A725 policies top out around 2.808 GHz. Treating all CPUs as one homogeneous cluster is therefore wrong: a blanket cap low enough to help thermals can push hot threads onto E-cores and create a larger performance loss than expected.

The utility's CPU helper discovers policies under `/sys/devices/system/cpu/cpufreq/policy*` at boot. It treats policies with hardware maximum frequency above 3,000,000 kHz as P-core policies, writes only their `scaling_max_freq`, and leaves lower-frequency E-core policies untouched. The default is:

```text
P-core ceiling: 3000 MHz
governor: schedutil
E-core ceiling: unchanged
```

Why 3000 MHz: community tuning found the upper part of the X925 frequency curve costs disproportionate power/heat for server-like inference workloads, while 3000 MHz retains most bursty CPU performance. This is not an official NVIDIA operating point. CPU rendering, compilation, tokenization, image/video preprocessing, and other CPU-heavy work should be measured before adopting it.

The utility refuses caps below 2808 MHz unless `--force` is used. At or below the A725 maximum, the kernel can migrate hot threads to E-cores without the user receiving the expected P-core performance, making the trade-off much less predictable.

The cap is installed as a systemd oneshot service so it survives reboot. Rollback removes the service and restores the first observed `scaling_min_freq`, `scaling_max_freq`, and governor values when available.

### CPPC autonomous selection

DGX OS 7.5 could expose `scaling_cur_freq` values around 3.9 GHz while the Cortex-X925 cores actually delivered roughly 1.38 GHz. The fix in DGX OS 7.6 is `options cppc_cpufreq auto_sel_mode=1` (verified on this kernel via `/sys/module/cppc_cpufreq/parameters/auto_sel_mode=Y`). Kernel 6.17 does not expose the parameter, so writing the modprobe option there would be ineffective. The utility reports the mode in `status`; `apply cppc` writes the option only when the running kernel exposes it and reports `N`, and requires a reboot.

Sources:

- [CPPC frequency-floor report](https://github.com/knapcio/GLM-5.3-Flash-4x-DGX-Spark-TP4/issues/7)
- [trevtravtrev/sparktuner](https://github.com/trevtravtrev/sparktuner)
- [NVIDIA DGX Spark porting and optimization guide](https://docs.nvidia.com/dgx/dgx-spark-porting-guide/latest/optimization.html)
- [NVIDIA forum: Let's optimize DGX Spark](https://forums.developer.nvidia.com/t/lets-optimize-dgx-spark/387929)

## 4. Unified memory, memory accounting, and earlyoom

### NVIDIA-documented architecture

NVIDIA documents that DGX Spark uses unified memory architecture: CPU, GPU, and other compute engines share DRAM rather than the GPU having a separate framebuffer. NVIDIA also documents that `nvidia-smi` may report memory usage as unsupported on this iGPU-style platform and that memory reporting on UMA systems can differ from what CUDA applications expect.

### Community-observed failure mode

Owners report that very large model loads can put the kernel into reclaim livelock: the kernel remains alive, but SSH, journald, storage journaling, and user processes stop making progress for tens of minutes. A particularly important community finding is that `MemAvailable` can be misleading on GB10 because some NVIDIA driver memory appears under `KReclaimable`; the kernel accounting treats it as theoretically reclaimable even when it is not available for prompt recovery in practice.

The `gb10-hardening` project uses this conservative estimate:

```text
TrueAvailable = MemAvailable - KReclaimable + SReclaimable
```

The utility displays that estimate in `sparktuner status`. It is a heuristic, not a kernel ABI or NVIDIA-supported memory measurement.

### Memory watermarks

The default setup writes:

```text
vm.min_free_kbytes=524288
vm.watermark_scale_factor=100
vm.watermark_boost_factor=0
```

That is a 512 MiB free-memory floor plus a larger scaled watermark, with watermark boosting disabled. The intent is to make kswapd start reclaim earlier and hold a steadier reserve before a sudden unified-memory GPU allocation leaves the kernel trying to recover memory while userspace, SSH, and storage are already stalled. Disabling the boost follows production-cluster operator practice, but the whole memory policy remains a conservative inference rather than an official NVIDIA requirement.

The trade-off is real: reserved memory is not immediately available to applications, and a workload intentionally using nearly all memory may prefer the kernel default. That is why the interactive/TUI setup explains the choice instead of treating it as invisible baseline tuning.

### earlyoom's role and limitation

The original recipe:

```text
EARLYOOM_ARGS="-m 5,3 -s 100,100"
```

uses upstream earlyoom's two-stage syntax:

- `-m 5,3`: SIGTERM when available memory falls to 5%; SIGKILL at 3%.
- `-s 100,100`: make swap effectively non-blocking, so memory pressure alone triggers action regardless of free swap.

earlyoom kills the process with the largest kernel `oom_score`. It is simple, small, and useful for ordinary userspace memory pressure. It is **not** a complete GB10 guard because:

- its input is still based on memory-accounting values that community testing shows can be misleading for NVIDIA driver allocations;
- it does not understand Docker/container ownership or workload criticality unless additionally configured;
- killing the largest process is sometimes exactly desired (the runaway model server) and sometimes harmful (a database, build job, or control-plane process).

The utility implements the requested earlyoom baseline because it is better than nothing and easy to inspect. It deliberately does not claim to solve the UMA livelock problem. Operators running critical multi-tenant workloads should evaluate a dedicated guard such as `gb10-hardening`, test it under their exact kernel/driver/container runtime, and understand what it will kill.

The managed configuration preserves an existing `--prefer` or `--avoid` regex and other non-threshold flags, replaces only `-m`/`-s`, and adds conservative defaults when the user has not supplied them. The default avoid regex protects `systemd`, `sshd`, `systemd-logind`, `dbus-daemon`, and `NetworkManager`; the default prefer regex favors common inference servers and Python. Existing arguments containing shell-unsafe quoting (for example `$(...)`, backticks, embedded quotes, or risky backslash escapes) are refused rather than re-emitted; the user is asked to edit `/etc/default/earlyoom` manually. `status` reports `systemd-oomd` state because running two OOM killers is not recommended.

### Cache drop and memory compaction

```bash
sync
echo 3 > /proc/sys/vm/drop_caches
echo 1 > /proc/sys/vm/compact_memory
```

Dropping caches can release page cache and reclaimable slab before a large model load. Compaction asks the kernel to consolidate fragmented memory. Neither is free:

- cache drop makes subsequent file reads slower;
- compaction can consume CPU and stall the host;
- neither changes memory that is genuinely in use;
- repeated cache dropping can hurt normal throughput.

The utility therefore exposes this as the explicit one-shot `clean` command rather than installing a periodic timer.

Sources:

- [NVIDIA DGX Spark known issues](https://docs.nvidia.com/dgx/dgx-spark/known-issues.html)
- [Adithya Rajendran: keeping a DGX Spark reachable under memory pressure](https://adithya-rajendran.com/blog/dgx-spark-unified-memory-oom-hardening)
- [Adithya-Rajendran/gb10-hardening](https://github.com/Adithya-Rajendran/gb10-hardening)
- [NVIDIA forum: mitigating OOM freezes on UMA systems](https://forums.developer.nvidia.com/t/mitigating-oom-system-freezes-on-uma-based-single-board-computers/362769)
- [earlyoom manpage](https://github.com/rfjakob/earlyoom/blob/master/MANPAGE.md)
- [graphwiz.ai: debugging unified-memory pressure in a two-node vLLM cluster](https://graphwiz.ai/content/ai/dgx-spark-vllm-oom-debugging/)

## 5. Display Reserved Memory Auto mode

NVIDIA documents a UEFI variable named `NvidiaDispFrmSizeRequest` for selecting how much unified memory is reserved for display/graphics use. The documented values are:

| Value | Mode |
| ---: | --- |
| 0 | Auto |
| 1 | 0.5 GB |
| 2 | 1 GB |
| 3 | 2 GB |
| 5 | 4 GB |

Auto adapts to whether a display is connected, but production-cluster measurements show that Auto can reserve about 1 GB when a large monitor is attached. The same operator reported that an explicit 0.5 GB reservation still supported the text console while raising headless usable memory from about 117.4 GiB to 119.0 GiB (+1.6 GiB; +2.0 GiB versus the stock desktop baseline). The utility therefore defaults to 0.5 GB for the headless server setup and Auto when `--keep-desktop` is chosen.

The utility writes the documented EFI request payload and reports that the request is consumed once at the next boot. It does not claim the change is immediate. Older firmware may ignore the variable; OEM GB10 firmware can differ from the DGX Spark Founders Edition implementation. Rollback writes the first observed mode when available and otherwise leaves the request unchanged; it does not default to 2 GB. The utility skips the write entirely when neither `NvidiaDispFrmSizeRequest` nor `NvidiaDispFrmStatus` exists, as is the case on an ASUS GX10 with the May 2026 BIOS.

NVIDIA's October 2026 firmware adds Dynamic Display Reserved Memory: Auto reserves about 512 MB in headless mode and adapts when a display is connected. The headless 0.5 GB default remains equivalent; Auto is the better choice on OTA2610+ when the desktop may be used.

Sources:

- [NVIDIA DGX Spark UEFI settings](https://docs.nvidia.com/dgx/dgx-spark/uefi-settings.html)
- [al-engr: DGX Spark — How We Run Them](https://al-engr.com/dgx-spark-how-we-run-them.html)
- [NVIDIA DGX Spark October 2026 release](https://forums.developer.nvidia.com/t/dgx-spark-software-updates-october-2026-release/386341)

## 6. Model loading, mmap, and NVMe read-ahead

### Read-ahead

The utility sets `/sys/block/<disk>/queue/read_ahead_kb` to 8192 KiB and installs a udev rule so the setting is reapplied when the disk appears. Larger read-ahead can improve long sequential reads, which are common when model shards are loaded eagerly.

Caveats:

- 8192 KiB is aggressive for mixed random I/O and can waste bandwidth.
- The disk containing `/` is not necessarily the disk containing model files. Use `lsblk` and pass `--disk`.
- The correct value depends on queue depth, filesystem layout, compression, encryption, and whether the model loader uses mmap.

### mmap behavior is a separate issue

Community benchmarks show very poor mmap-mediated model-load behavior on some GB10 kernel/software combinations. One widely referenced report measured approximately:

| Loader/kernel | mmap | no-mmap / eager |
| --- | ---: | ---: |
| llama.cpp gpt-oss-120b, stock 6.11 kernel | 1m44s | 56s |
| llama.cpp gpt-oss-120b, custom 6.17.1 kernel | 1m30s | 22s |
| vLLM Qwen3-Next-80B default safetensors mmap | 8m41s | 1m28s eager |

Those numbers are community measurements from particular versions, not guarantees. Eager/no-mmap loading can use substantially more host memory because weights are copied rather than demand-paged. That trade-off matters on UMA because host memory and model memory share the same pool.

Read-ahead cannot fix one-page-at-a-time mmap fault overhead. It mainly helps sequential file reading. Runtime-specific choices such as llama.cpp `--no-mmap`, `--mlock`, or vLLM eager safetensors loading belong in the workload configuration after checking the exact engine version's documentation.

### CDMM/NUMA driver mode

GB10's NVIDIA driver defaults to CDMM (`CoherentGPUMemoryMode` empty/driver). A reproducible forum report showed 21.9 GB weight loads stalling near 22 MB/s in CDMM mode and recovering to roughly 198 MB/s with:

```text
options nvidia NVreg_CoherentGPUMemoryMode=numa
```

The report measured vLLM load phases improving from 400-900 s to 141 s and SGLang from over 48 minutes to 6 minutes. NVIDIA's HPC guidance recommends NUMA for unified-memory HPC applications, while other guidance prefers CDMM for containerized/Kubernetes deployments. The utility therefore keeps driver mode as the default and exposes `apply driver --coherent-mode numa` as an explicit, reboot-required opt-in. `apply driver --coherent-mode driver` removes the managed file instead of writing an explicit `=driver` option, so the driver returns to its stock CDMM default. Rollback restores the prior modprobe file and regenerates initramfs.

Sources:

- [NVIDIA forum: very slow mmap affecting model loading](https://forums.developer.nvidia.com/t/very-slow-mmap-on-dgx-spark-that-affects-model-loading-questions-to-nvidia/349886)
- [lmstudio-ai/lms issue documenting mmap and no-mmap measurements](https://github.com/lmstudio-ai/lms/issues/366)
- [Example owner configuration combining no-mmap, mlock, and read-ahead](https://git.harivan.sh/harivansh-afk/nix/commit/f819c96dabe35f0c453da031d5c3e53d0ff6e2eb)
- [CDMM weight-loading thread](https://forums.developer.nvidia.com/t/dgx-spark-gb10-cdmm-driver-mode-stalls-weight-loading-at-22-mb-s-nvreg-coherentgpumemorymode-numa-fixes-it/389131)
- [NVIDIA: memory management on hardware-coherent platforms](https://developer.nvidia.com/blog/understanding-memory-management-on-hardware-coherent-platforms)

## 7. Headless operation and idle services

### Headless boot

```bash
systemctl set-default multi-user.target
```

prevents the graphical desktop from starting at boot. It does not remove packages and is easy to reverse with `graphical.target`. This is the safest way to reclaim desktop memory because unified memory used by GNOME, Xorg/Wayland, remote desktop services, and desktop applications is memory unavailable to models.

Published measurements differ by version and configuration. Community reports range from a few hundred MiB of direct graphics/desktop usage to multiple GiB when the broader GNOME session and applications are included; idle wall-power savings are often reported around 3-8 W. Treat these as approximate.

**Do not** solve this by blindly running `apt purge --auto-remove` against the desktop. A community dry-run found dependency cascades involving `ubuntu-desktop` and NVIDIA/Spark platform packages. Leaving the packages installed but unused is safer and costs disk space rather than model memory.

### Services

The utility has three explicit service modes:

| Mode | Meaning |
| --- | --- |
| `basic` | Bluetooth, CUPS, cups-browsed, cups.path, snapd core/socket/seeded units, and the snap repair timer |
| `standard` | `basic` plus, when the user accepts that choice, DGX Dashboard/dashboard-admin |
| `extended` | `standard` plus avahi, ModemManager, apport, and GNOME remote desktop |

It does not uninstall snaps or purge snapd. If a workflow uses snap-installed software, keep snapd enabled.

### Service memory protection

`gb10-hardening` reports that `ssh.service` and `systemd-journald.service` are the two services whose loss most often makes a loaded Spark unreachable, and recommends `MemoryMin`, `CPUWeight`, and `IOWeight` drop-ins plus `MemoryLow` on `user.slice`. The utility exposes this as the opt-in `protect` target. It does not set `OOMScoreAdjust=-1000` by default because sources disagree about sshd score inheritance; `--protect-oom-score` enables it explicitly. On a socket-activated SSH setup, the drop-in still applies to each spawned `ssh.service` invocation, but the utility does not switch activation modes automatically.

### Fan and EC safety

October 2026 EC 3.13.7 changed fan behavior: the default curve idles around 2,050 RPM until roughly 80 °C, and third-party fan-control overrides changed. Loading a fan-control module without its daemon can leave fans at zero RPM and clamp the GPU. The utility does not install fan control. Before switching to headless it blocks only when `/sys/module/dgx_ec_fan_control` is loaded and no `dgx-fan-control`/`dgx-fan-daemon` unit is active; `--force` overrides. `status` and `doctor` report EC version, fan RPM when exposed, and hottest thermal zone.

DGX Dashboard is a separate interactive/TUI choice because NVIDIA explicitly recommends it as the primary update path. Community measurements also report that dashboard update checks can consume meaningful memory. That is a real reason to disable it on a manually administered headless node, but doing so shifts responsibility for driver, OS, and firmware updates to the administrator.

`fwupd-refresh.timer` is intentionally not disabled in any mode. Production cluster operators sometimes turn it off and refresh metadata manually, but stale metadata can hide new BIOS/firmware updates from typical users. The upstream timer is also not a memory-resident service: its unit uses a systemd timer to run `fwupd-refresh.service`, which is `Type=oneshot` and exits after `fwupdmgr refresh`. The utility keeps that vendor mechanism enabled and manages only its schedule through a systemd drop-in. The default is daily at 06:00 local time with no randomized delay; users can choose another `HH:MM` or keep the distro's hourly randomized cadence with `--firmware-refresh-time vendor`.

Other services mentioned in community debloat lists—packagekit, telemetry, udisks2, PipeWire, multipathd, and rsyslog—are intentionally not in any built-in mode. Some are D-Bus activated, some have update, boot/storage, logging, or support implications, PipeWire is per-user, and masking units is more intrusive than disabling them. Advanced users can make that decision explicitly after checking their own use of printing, local discovery, crash reporting, audio, removable media, multipath storage, firmware metadata, and system logs.

Firmware and OTA updates may re-enable services. Re-run `sparktuner status` or the desired `apply` command after major updates.

Sources:

- [NVIDIA forum: Let's optimize DGX Spark](https://forums.developer.nvidia.com/t/lets-optimize-dgx-spark/387929)
- [Techno Tim: Ubuntu Server on DGX Spark](https://technotim.com/posts/ubuntu-gb10/)
- [gb10-hardening](https://github.com/Adithya-Rajendran/gb10-hardening)
- [DGX Spark fan tuning](https://github.com/tenhkspark/dgx-spark-fan-tuning)
- [NVIDIA forum: memory creep on DGX Spark](https://forums.developer.nvidia.com/t/memory-creep-on-dgx-spark-where-your-128-gb-actually-goes-and-how-to-stop-it/364886)
- [spark-ds41f recovery notes](https://github.com/christopherowen/spark-ds41f/blob/main/host/recovery/README.md)

## 8. Firmware and OS updates

NVIDIA's official manual update path for DGX Spark Founders Edition is:

```bash
sudo apt update
sudo apt dist-upgrade
sudo fwupdmgr refresh
sudo fwupdmgr upgrade
sudo reboot
```

NVIDIA also says DGX Dashboard is the preferred update interface because it uses the tested NVIDIA update path. Before updates, NVIDIA advises stable power, closing applications, having a recovery plan, and using maintenance windows where possible.

As of the release notes checked during this research, NVIDIA listed these current Founders Edition component versions:

| Component | Version |
| --- | --- |
| DGX OS | 7.6.0 |
| GPU driver | 580.178.04 (580.196.07 observed on an ASUS GX10) |
| CUDA toolkit | 13.0.3 |
| Canonical kernel | 7.0.0-1019 (7.0.0-1027 observed) |
| UEFI | 1.111.17 on Founders Edition; ASUS GX10 reported 0x03000007/0x00000516 |
| Embedded Controller | 3.13.7 on Founders Edition; ASUS GX10 reported 0x02000006 |
| USB PD | 0.5.25 |
| TPM | 7.516.1 |
| SoC | 2.158.15 |

Those versions apply to DGX Spark Founders Edition; NVIDIA explicitly warns that partner GB10 systems may not receive updates at the same time. Do not assume an ASUS, Dell, Lenovo, or other GB10 machine uses the same cadence or payload.

The utility keeps fwupd installed and exposes `fwupdmgr refresh` and `fwupdmgr upgrade` through `sudo sparktuner firmware`. It does not include firmware in `all`, because "apply every tuning" should not silently perform a firmware update.

Sources:

- [NVIDIA OS and Component Update Guide](https://docs.nvidia.com/dgx/dgx-spark/os-and-component-update.html)
- [NVIDIA DGX Spark release notes](https://docs.nvidia.com/dgx/dgx-spark/release-notes.html)
- [NVIDIA custom installation notes mentioning fwupdtool/fwupdmgr](https://docs.nvidia.com/dgx/dgx-spark/enterprise-custom-install.html)
- [fwupd upstream timer unit](https://github.com/fwupd/fwupd/blob/main/data/motd/fwupd-refresh.timer)
- [fwupd upstream refresh service](https://github.com/fwupd/fwupd/blob/main/data/motd/fwupd-refresh.service.in)

## 9. Considered and intentionally omitted

### Network sysctls and BBR

Some tuning projects enable BBR, larger socket buffers, and cluster-network tuning. Those are useful in some multi-node inference deployments but irrelevant or wrong for others. They are workload/network architecture changes, not day-one GB10 correctness fixes.

### GPU clock autotuning

Benchmarking every clock cap can find a machine-specific optimum, but a meaningful benchmark takes time, heats the machine, depends on the exact model and engine, and can still be invalidated by concurrency or ambient temperature. The utility exposes `--gpu` instead of pretending one benchmark fits every workload.

### Service memory reservations and dedicated OOM guards

The `gb10-hardening` work suggests protecting SSH/journald and using a dedicated guard can help keep a box reachable. Its own documentation notes that successful tests used particular thresholds and that newer defaults need validation. This utility now implements the service-protection drop-ins as the opt-in `protect` target, but deliberately does not implement a custom killing policy or a memguard-style daemon. Use `protect` for reachability and evaluate a dedicated guard separately for multi-tenant workloads.

### Masking update-related services

Masking packagekit, fwupd, telemetry, or udisks2 can reduce background activity but also changes update and support behavior. Masking is stronger than disabling and easier to forget. The conservative utility does not do it.

### Zswap/zram/swap design

Swap behavior on a UMA GPU box is complicated. More swap can delay failure but increase thrashing; too little can make allocation failure sharper. There is not enough workload-independent evidence for a universal default.

### Persistence mode

`nvidia-smi -pm 1` is useful on many discrete-GPU servers, but GB10's integrated/power-management behavior is not the same as a PCIe card server, and no strong evidence was found that it belongs in the day-one baseline.

## 10. CLI and TUI design practices

The interface follows these practical rules from established CLI guidance:

- Human-first defaults: common recommendations are preselected, but consequential choices state the trade-off before application.
- Prompt only for real choices: low-impact `time` and `storage` are baseline; clock caps, memory policy, OOM killing, EFI display memory, headless boot, services, and dashboard behavior are explicit.
- Never require prompting: `--yes`, `--skip`, `--keep-desktop`, `--keep-dashboard`, and the tuning value flags provide a complete noninteractive path.
- Detect interactivity: the TUI is used only when stdin/stdout are terminals; small terminals fall back to plain yes/no prompts; non-TTY use fails safely unless `--yes` is supplied. Application progress stays inside the TUI with indeterminate braille spinners, semantic step states, and bounded live output rather than dropping the user into raw command output.
- Plain output remains useful: color is optional and honors `NO_COLOR`; the underlying commands are simple, stable verbs (`setup`, `apply`, `status`, `doctor`, `undo`, `clean`, `firmware`).

Sources:

- [Command Line Interface Guidelines](https://clig.dev/)
- [Vercel CLI design guidelines](https://vercel.com/design/cli)

## 11. Practical validation checklist

After applying the selected setup on a real GB10 machine:

```bash
sparktuner status
sparktuner doctor
chronyc tracking
nvidia-smi
nvidia-smi --query-gpu=pstate,clocks.current.graphics,clocks_throttle_reasons.active --format=csv
systemctl status dgxgb10-gpu.service --no-pager
systemctl status dgxgb10-cpu.service --no-pager
systemctl status earlyoom --no-pager
fwupdmgr get-devices --json
udevadm test /sys/block/nvme0n1 2>&1 | grep read_ahead || true
cat /sys/block/nvme0n1/queue/read_ahead_kb
grep CoherentGPUMemoryMode /proc/driver/nvidia/params
```

Then validate with the actual workload:

1. Record stock temperature, power, clock, prefill time, decode throughput, and load time.
2. Apply the cap.
3. Repeat the same workload with the same model, engine flags, context, concurrency, and ambient conditions.
4. Keep the cap only if its thermal/power benefit is worth the measured compute cost.
5. After a firmware or DGX OS update, recheck services and time synchronization because update machinery can re-enable units.
6. After `driver` or `cppc`, reboot and verify `/proc/driver/nvidia/params` and `cppc auto_sel_mode` before trusting the change.
