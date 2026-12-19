# Research notes: DGX Spark / GB10 system tuning

> v0.4 generalises the utility beyond GB10. RTX/local-AI hardware capability, power/clock evidence, advisory-only decisions, and non-automation exclusions are documented separately in [v0.4-local-ai-evidence.md](v0.4-local-ai-evidence.md).

Research date: 2026-12-09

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
| Unified-memory pressure | NVIDIA confirms UMA architecture; community shows accounting gaps | Conservative memory watermarks, watermark boost disabled, a non-lethal pressure/fragmentation watchdog, and an optional guarded OOM target with configurable earlyoom backstop | Watermarks reserve memory; kernel/RSS victim selection can still be wrong for NVIDIA driver allocations; watchdog kill mode is optional and hardware-validation-dependent; compaction can briefly stall |
| Model-load storage behaviour | Multiple community benchmarks | Raise read-ahead on the root disk | Read-ahead does not fix slow mmap fault behaviour; model disk may not be the root disk |
| Display memory reservation | NVIDIA UEFI documentation plus production-cluster measurements | Request 0.5 GB for headless setup or Auto when keeping the desktop | Applies only at next boot; older firmware may ignore it |
| Headless boot | Community measurements, low technical risk when desired | Explicit interactive/TUI choice using `multi-user.target` | Do not purge desktop packages; display access will not return until the target is changed back |
| Idle services | Community operational experience | Conservative service modes, with dashboard as an explicit choice | DGX Dashboard is NVIDIA's preferred update interface |
| Firmware | NVIDIA documentation | Explicit `firmware` command only | Founders Edition guidance does not necessarily apply to partner GB10 systems |
| Docker runtime | Community hardening projects | Explicit merge-only `docker` target | Restarting Docker can interrupt running containers |
| Networking | Cluster measurements favour MTU/rail correctness over generic sysctls | Read-only ConnectX-7 MTU/rail diagnostics | No automatic network mutation because remote lockout risk is high |
| Wi-Fi/persistence | Community operational tuning | Explicit small opt-in targets | Small idle cost/behaviour change; not part of baseline |
| kdump/crashkernel | Community measurement of reserved memory | Explicit memory-over-crash-diagnostics target | Reboot required; kernel crash dumps are sacrificed |
| CLI/TUI behaviour | Established CLI guidelines | Interactive TUI by default, plain-prompt fallback, complete noninteractive flags | Prompts are never the only way to automate a decision |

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

In that test, decode was memory-bandwidth-bound and changed little, while compute-bound prefill became about 4% slower. A broader community synthesis found similar results: 2100-2200 MHz often removes most thermal throttling and reduces power substantially, with small single-stream decode cost but measurable prefill/compute cost. A newer NVIDIA forum optimisation thread reports that 1800 MHz is the top of the GPU energy sweet spot: decode remains near stock in memory-bandwidth-bound serving, while wall power and watt-hours per token improve further. Because compute-bound prefill still scales with clock, the utility treats 1800-2000 MHz as maximum-efficiency options rather than the default; operators optimising diffusion, video, long-context prefill, or other compute-heavy work can tune upward, use `uncapped`, or benchmark their own workload.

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

Sources:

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

The utility displays that estimate in `systemoptimiser status`. It is a heuristic, not a kernel ABI or NVIDIA-supported memory measurement.

### Memory watermarks

The default setup writes:

```text
vm.min_free_kbytes=524288
vm.watermark_scale_factor=100
vm.watermark_boost_factor=0
```

That is a 512 MiB free-memory floor plus a larger scaled watermark, with watermark boosting disabled. The intent is to make kswapd start reclaim earlier and hold a steadier reserve before a sudden unified-memory GPU allocation leaves the kernel trying to recover memory while userspace, SSH, and storage are already stalled. Disabling the boost follows production-cluster operator practice, but the whole memory policy remains a conservative inference rather than an official NVIDIA requirement.

The trade-off is real: reserved memory is not immediately available to applications, and a workload intentionally using nearly all memory may prefer the kernel default. That is why the interactive/TUI setup explains the choice instead of treating it as invisible baseline tuning.

### OOM protection design

The original recipe:

```text
EARLYOOM_ARGS="-m 5,3 -s 100,100"
```

uses upstream earlyoom's two-stage syntax: SIGTERM at 5% available memory, SIGKILL at 3%, and `-s 100,100` so low swap does not block action. That RAM-only behaviour is understandable on GB10 because GPU-resident unified memory cannot swap, but it is not safe as a universal default. A large resident inference server can legitimately sit near that boundary, earlyoom has no hysteresis, and kernel `oom_score` does not reliably attribute NVIDIA driver memory to the process that caused it. Small login or control-plane helpers can therefore outrank the real workload.

The utility now separates two roles:

1. **Memory watchdog:** installed by `memory`, non-lethal by default. It watches `MemAvailable`, `MemFree`, the conservative GB10 estimate, PSI memory pressure, allocation rate, swap-drain rate, and order-10 fragmentation. Under pressure it first uses root cgroup `memory.reclaim` with `swappiness=0` to evict file cache without swapping, compacts only when fragmentation gates are safe, and logs the victim it would select.
2. **Optional guarded OOM target:** `systemoptimiser apply oom` enables watchdog kill mode and installs earlyoom as a secondary conventional-memory backstop. The default backstop is swap-aware and uses absolute thresholds (3 GiB TERM / 1.5 GiB KILL) rather than fixed percentages. Expert `--oom-policy ram-only` restores the swap-ignoring trigger shape, but remains explicitly experimental.

earlyoom is configured with workload `--prefer` and critical-service `--avoid` regexes. Those patterns matter, but they are not a complete fix on Ubuntu 24.04: earlyoom 1.7 lacks upstream's newer `--ignore` and cannot understand NVIDIA UMA ownership. The utility therefore treats earlyoom as a fallback for ordinary processes, not the primary UMA guard. `--oom-prefer`, `--oom-avoid`, `--oom-term-mib`, `--oom-kill-mib`, optional `--oom-kill-group`, and the watchdog `--memguard-soft-gib`/`--memguard-hard-gib` floors are exposed because workload names, headroom, and blast radius are machine-specific.

The utility also preserves safe user-owned earlyoom configuration when reapplying `oom`: unknown flags, a custom report interval, and custom prefer/avoid regexes survive, while the utility replaces only the managed thresholds/policy. Malformed configuration or shell-expansion-shaped tokens stop the apply instead of being rewritten silently. Explicit `--oom-prefer`/`--oom-avoid` values override preserved regexes and are forwarded to SSH targets.

When watchdog kill mode is enabled, victim selection uses NVML per-process GPU memory when fresh data is available. If NVML is absent or stalled, it falls back to processes holding `/dev/nvidia*` descriptors plus a reduced `VmSize` heuristic. Protected process names, negative `oom_score_adj`, PID 1, and the watchdog itself are excluded. The watchdog sends SIGTERM first, escalates to SIGKILL only if pressure persists after a grace period, and applies cooldown/rate limits. It intentionally does not use RSS alone and does not kill Docker or containerd merely because they are large.

The service adds `OOMScoreAdjust=-1000`, small `MemoryMin`, CPU weight, and IO weight drop-ins for NetworkManager, systemd-resolved, systemd-journald, systemd-logind, dbus, and earlyoom. SSH is deliberately not OOM-protected because SSH-launched inference processes can inherit that protection and hide the true memory hog. The service protection takes effect when those services restart or at the next boot; rollback removes only the drop-ins managed by this utility.

This design is still a userspace mitigation, not a correctness proof. It cannot guarantee victory over a multi-GiB/s allocation ramp, NVML can stall while another process is inside an allocation ioctl, and the fallback cannot perfectly reconstruct process trees or containers. The right long-term fixes are NVIDIA cgroup/dmem accounting plus application-level memory budgets. Until those are available in the shipping GB10 stack, physical workload validation is mandatory before trusting kill mode on a production machine.

### Device-memory accounting and forensic readiness

The unified-memory containment problem is now independently documented by several adjacent projects. `gpu-oom-guard` describes a real 128 GB GB10 incident in which driver allocations reached 98.5% of RAM while only about 65 MiB remained as ordinary anonymous memory; the kernel OOM killer did not fire, swap thrashed, remote access died, and the machine required a power cycle. `blackbox` measured a PyTorch CUDA allocation of 7 GiB increasing the process cgroup's `memory.current` by only about 15 MiB on its GB10 stack. Alan Turing Institute's `preflight` project independently treats NVIDIA allocation failure and cache-first reclaim as operational risks rather than solved problems.

Linux 6.17 documents the cgroup v2 `dmem` controller for device-memory regions. This is the right long-term shape: registered device memory can be accounted and limited separately from ordinary RAM. The measured caveat is important: `blackbox` reports that kernel `6.17.0-1032-nvidia` exposed `dmem`, but NVIDIA driver `580.178.04` registered no regions in root `dmem.capacity` on its test host. Newer NVIDIA open-driver source contains `dmem` registration/charging paths, and `blackbox` prototyped a patched 580 module with successful accounting in one system, but that is not a shipping NVIDIA GB10 guarantee and is not something this utility patches or installs.

`sparktuner` therefore exposes `dmem` registration as read-only diagnostics. When the controller exists but no regions are registered, users are warned that ordinary cgroup, systemd, Docker, or container memory limits may not contain CUDA allocations on that kernel/driver stack. This explains why the userspace watchdog remains necessary without pretending a container memory limit is sufficient.

The same failure literature shows why diagnostics matter before mutation: one GUI failure left no root cause because core dumps were not captured, and NVIDIA issue threads often end without Xid, PCIe/AER, or crash evidence. `doctor` now reports `core_pattern`/`systemd-coredump` readiness and recent NVIDIA Xid, fallen-off-bus, and GSP kernel-log indicators. It does not install coredump services, increase dump sizes, or change hardware-watchdog policy automatically because those choices have storage, privacy, reboot, and fleet-support trade-offs.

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

The utility therefore exposes the full cache-drop plus compaction sequence as the explicit one-shot `clean` command. It does **not** install a periodic cache-drop timer.

Fragmentation is a related but distinct failure mode. A multi-node DeepSeek incident found model loading can exhaust high-order free-memory blocks even while several GiB appear free: order-10 blocks fell to zero, NVIDIA allocation then failed, and loaded nodes livelocked. Writing `1` to `/proc/sys/vm/compact_memory` restored high-order blocks in the report, and one fleet used a conservative trigger of fewer than four order-10 blocks, more than 12 GiB shown in `MemAvailable`, and at most one compaction every 300 seconds.

The memory watchdog uses those fragmentation gates with one extra safety correction: because `MemAvailable` itself can overstate usable memory on GB10, it uses the conservative estimate (`MemAvailable - KReclaimable + SReclaimable`) for the 12 GiB headroom check. It sums order-10 blocks across zones in `/proc/buddyinfo` and compacts only when memory still appears plentiful. That distinction matters because compaction during genuine memory pressure can fight reclaim and stall the host. Unlike the one-shot `clean` command, the watchdog does not drop caches; when pressure is present it first asks the root cgroup to reclaim file cache with `swappiness=0`. This remains a pragmatic mitigation rather than a proof of safety. The service has `OOMScoreAdjust=-1000` so it should survive long enough to observe and report pressure, and `reset memory` removes it with the sysctl file.

Evidence is not uniform about watermark policy. Some hardening guides recommend a larger `min_free_kbytes` or `watermark_scale_factor`; the fragmentation incident reports that both livelocked loaded nodes under its workload. The current defaults therefore remain the existing conservative utility policy rather than an aggressive new escalation. Physical GB10 workload validation is still required before making them more aggressive.

Sources:

- [NVIDIA DGX Spark known issues](https://docs.nvidia.com/dgx/dgx-spark/known-issues.html)
- [Adithya Rajendran: keeping a DGX Spark reachable under memory pressure](https://adithya-rajendran.com/blog/dgx-spark-unified-memory-oom-hardening)
- [Adithya-Rajendran/gb10-hardening](https://github.com/Adithya-Rajendran/gb10-hardening)
- [NVIDIA forum: mitigating OOM freezes on UMA systems](https://forums.developer.nvidia.com/t/mitigating-oom-system-freezes-on-uma-based-single-board-computers/362769)
- [earlyoom manpage](https://github.com/rfjakob/earlyoom/blob/master/MANPAGE.md)
- [X1X1010/memguard: GB10 pressure, NVML attribution, and reclaim design](https://github.com/X1X1010/memguard)
- [graphwiz.ai: debugging unified-memory pressure in a two-node vLLM cluster](https://graphwiz.ai/content/ai/dgx-spark-vllm-oom-debugging/)
- [Geeta Chauhan: Hardening Your DGX Spark for AI Workloads](https://geetachauhan.substack.com/p/hardening-your-dgx-spark-for-ai-workloads)
- [MiaAI Lab: multi-node fragmentation incident and compaction measurements](https://github.com/MiaAI-Lab/DeepSeek-v4.1-Flash-DGX-Sparks/issues/23)

## Runtime-owned Basalt Qwen4 prefill flag

The public [`aktor-lab/Qwen4-Basalt-NVFP4`](https://github.com/aktor-lab/Qwen4-Basalt-NVFP4) recipe documents `-- --exp prefill_p2=1` as a strictly opt-in Tier-B1 fast-lossy prefill mode for its Basalt/Qwen4 serving stack. The most relevant evidence is a [fresh-clone DGX Spark receipt](https://github.com/aktor-lab/Qwen4-Basalt-NVFP4/tree/main/receipts/gb10-basalt-2564611b5f-prefill-p2-20261213) for engine pin `2564611b5f` on one GB10 system with a 2,200 MHz cap:

- 5,598-token cold prompts: 3,597.5 -> 5,195.0 server tokens/s (+44.4%) in the 16K benchmark;
- 11,056-token cold prompts: 4,374.5 -> 5,439.5 server tokens/s (+24.3%) in the 16K benchmark;
- default 128K live-server runs: +38.3% and +23.1% for the same two prompt sizes;
- greedy outputs remained coherent in the sampled responses but diverged in wording after 50-84 characters, and the receipt explicitly makes no `KL = 0` claim;
- exact parity mode intentionally refuses the flag, confirming that it is numerically lossy rather than a free system optimisation.

This is real, unusually well-instrumented evidence, but it remains one machine, one engine pin, one model/runtime stack, and workload-limited sampling rather than a universal GB10 result. It also cannot be applied generically by this utility: it belongs in the user's Basalt launch command and may alter generated outputs. `sparktuner` therefore treats it as a read-only experimental advisory, prints it only when a local `Qwen4-Basalt-NVFP4` checkout is detected, and deliberately does not edit `tools/start.sh`, install the recipe, or add a system-level toggle. Credit: Aktor Lab equal collaborators Lasse (`Maxrio9`) and Niklas Lenz (`Nipale-ai`), building on Jesus Gulfo's `jesdga95/basalt` and Alibaba's Qwen.

## Preflight detection, hardware guards, and cross-Spark sync

Before local or remote apply, the optimiser prints a preflight summary covering OS/kernel/DGX release/driver, detected ConnectX topology, display EFI-variable support, fan-controller state, and CPPC capability. Unsupported or unknown hardware capabilities are skipped or warned rather than treated as universal truths. This matters because GB10 systems are not one homogeneous OEM/firmware/networking population.

Three experimental hardware workarounds are explicit targets, not part of the default setup:

- `driver --coherent-mode numa` writes an NVIDIA coherent-memory module option and regenerates initramfs for users evaluating specific CDMM weight-loading stalls;
- `cppc` enables `cppc_cpufreq.auto_sel_mode` only when the kernel exposes that parameter and it is currently disabled;
- `protect` uses MemoryMin/CPU/IO weighting for the SSH listener, journald, and user slice, deliberately avoiding strong SSH OOM-score protection because child inference processes inherit negative `oom_score_adj` values.

The display target refuses to write EFI variables when neither NvidiaDispFrm request nor status variables are exposed. The headless target warns or refuses when a loaded fan-control module has no active fan daemon, because headless boot must not create an unmanaged thermal path.

`systemoptimiser cluster` implements the cross-Spark idea conservatively: it detects trusted GB10 SSH peers from SSH config/known_hosts, requires existing key/agent trust, never accepts new host keys during discovery, and applies only an explicit target plan sequentially through temporary remote payloads. `--hosts` adds explicit comma-separated targets, `--include-local` can make the controller Spark the first target, and `--ssh-via` uses standard OpenSSH ProxyJump when peers are reachable only through one bastion Spark. Every target is probed and green-lit before any mutation, including passwordless sudo when the selected UI/noninteractive path cannot answer sudo prompts. It is not a cluster orchestrator, does not scan arbitrary networks, does not install the utility permanently on peers or the relay, and stops after the first host failure.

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

The utility writes the documented EFI request payload and reports that the request is consumed once at the next boot. It does not claim the change is immediate. Older firmware may ignore the variable; OEM GB10 firmware can differ from the DGX Spark Founders Edition implementation. Rollback writes the first observed mode when available, defaulting to 2 GB if no prior mode was readable.

Sources:

- [NVIDIA DGX Spark UEFI settings](https://docs.nvidia.com/dgx/dgx-spark/uefi-settings.html)
- [al-engr: DGX Spark — How We Run Them](https://al-engr.com/dgx-spark-how-we-run-them.html)

## 6. Model loading, mmap, and NVMe read-ahead

### Read-ahead

The utility sets `/sys/block/<disk>/queue/read_ahead_kb` to 8192 KiB and installs a udev rule so the setting is reapplied when the disk appears. Larger read-ahead can improve long sequential reads, which are common when model shards are loaded eagerly.

Caveats:

- 8192 KiB is aggressive for mixed random I/O and can waste bandwidth.
- The disk containing `/` is not necessarily the disk containing model files. Use `lsblk` and pass `--disk`.
- The correct value depends on queue depth, filesystem layout, compression, encryption, and whether the model loader uses mmap.

### mmap behaviour is a separate issue

Community benchmarks show very poor mmap-mediated model-load behaviour on some GB10 kernel/software combinations. One widely referenced report measured approximately:

| Loader/kernel | mmap | no-mmap / eager |
| --- | ---: | ---: |
| llama.cpp gpt-oss-120b, stock 6.11 kernel | 1m44s | 56s |
| llama.cpp gpt-oss-120b, custom 6.17.1 kernel | 1m30s | 22s |
| vLLM Qwen3-Next-80B default safetensors mmap | 8m41s | 1m28s eager |

Those numbers are community measurements from particular versions, not guarantees. Eager/no-mmap loading can use substantially more host memory because weights are copied rather than demand-paged. That trade-off matters on UMA because host memory and model memory share the same pool.

Read-ahead cannot fix one-page-at-a-time mmap fault overhead. It mainly helps sequential file reading. Runtime-specific choices such as llama.cpp `--no-mmap`, `--mlock`, or vLLM eager safetensors loading belong in the workload configuration after checking the exact engine version's documentation.

Sources:

- [NVIDIA forum: very slow mmap affecting model loading](https://forums.developer.nvidia.com/t/very-slow-mmap-on-dgx-spark-that-affects-model-loading-questions-to-nvidia/349886)
- [lmstudio-ai/lms issue documenting mmap and no-mmap measurements](https://github.com/lmstudio-ai/lms/issues/366)
- [Example owner configuration combining no-mmap, mlock, and read-ahead](https://git.harivan.sh/harivansh-afk/nix/commit/f819c96dabe35f0c453da031d5c3e53d0ff6e2eb)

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
| `basic` | Bluetooth, CUPS, cups-browsed, snapd core/socket/seeded units, and the snap repair timer |
| `standard` | `basic` plus, when the user accepts that choice, DGX Dashboard/dashboard-admin |
| `extended` | `standard` plus avahi, ModemManager, and apport |

It does not uninstall snaps or purge snapd. If a workflow uses snap-installed software, keep snapd enabled.

DGX Dashboard is a separate interactive/TUI choice because NVIDIA explicitly recommends it as the primary update path. Community measurements also report that dashboard update checks can consume meaningful memory. That is a real reason to disable it on a manually administered headless node, but doing so shifts responsibility for driver, OS, and firmware updates to the administrator.

`fwupd-refresh.timer` is intentionally not disabled in any mode. Production cluster operators sometimes turn it off and refresh metadata manually, but stale metadata can hide new BIOS/firmware updates from typical users. The upstream timer is also not a memory-resident service: its unit uses a systemd timer to run `fwupd-refresh.service`, which is `Type=oneshot` and exits after `fwupdmgr refresh`. The utility keeps that vendor mechanism enabled and manages only its schedule through a systemd drop-in. The default is daily at 06:00 local time with no randomized delay; users can choose another `HH:MM` or keep the distro's hourly randomized cadence with `--firmware-refresh-time vendor`.

Other services mentioned in community debloat lists—packagekit, telemetry, udisks2, PipeWire, multipathd, and rsyslog—are intentionally not in any built-in mode. Some are D-Bus activated, some have update, boot/storage, logging, or support implications, PipeWire is per-user, and masking units is more intrusive than disabling them. Advanced users can make that decision explicitly after checking their own use of printing, local discovery, crash reporting, audio, removable media, multipath storage, firmware metadata, and system logs.

Firmware and OTA updates may re-enable services. Re-run `systemoptimiser status` or the desired `apply` command after major updates.

Sources:

- [NVIDIA forum: Let's optimize DGX Spark](https://forums.developer.nvidia.com/t/lets-optimize-dgx-spark/387929)
- [Techno Tim: Ubuntu Server on DGX Spark](https://technotim.com/posts/ubuntu-gb10/)
- [NVIDIA forum: memory creep on DGX Spark](https://forums.developer.nvidia.com/t/memory-creep-on-dgx-spark-where-your-128-gb-actually-goes-and-how-to-stop-it/364886)
- [spark-ds41f recovery notes](https://github.com/christopherowen/spark-ds41f/blob/main/host/recovery/README.md)

## 8. Optional runtime hardening and network diagnostics

These targets are deliberately outside `setup` and the low-impact baseline. They are applied only when named explicitly, for example `sudo systemoptimiser apply docker persistence wifi`.

### Docker runtime hardening

Community DGX Spark hardening projects converge on a small set of Docker serving defaults:

- NVIDIA as the default container runtime;
- bounded `json-file` logs (`50m`, three files) so model-serving logs cannot fill the root disk;
- high `nofile` and unlimited `memlock` defaults for inference servers that open many files or pin memory.

The implementation merges missing keys into `/etc/docker/daemon.json` rather than replacing the file. Existing user values win, including nested values such as a custom runtime argument. Invalid JSON causes a refusal rather than an overwrite because Docker may fail to start if the file is corrupted. Applying the target can restart Docker, so it is not safe as an invisible baseline. Rollback restores the exact prior file or removes the file when it did not exist.

### Wi-Fi power saving and NVIDIA persistence

`dgx-spark-tune` disables NetworkManager Wi-Fi power saving. On GB10 this can reduce latency surprises on systems that genuinely use Wi-Fi, but Wi-Fi remains unsuitable as a cluster-data or reliable control-plane network. The target writes a NetworkManager drop-in only when a Wi-Fi interface is detected, and the note warns that reconnection or reboot may be needed. It is reversible and does not attempt driver-level `iw` mutation.

The same community tuning enables `nvidia-persistenced`, which keeps the NVIDIA driver initialised and reduces repeated first-use latency. The cost is a small resident service and potentially slightly higher idle power. It is therefore an explicit opt-in target rather than part of the baseline.

### kdump and crashkernel memory

Marcin Junczys-Dowmunt measured about 2.125 GiB reserved by `crashkernel=2G` on DGX Spark. Disabling kdump can therefore reclaim substantial unified memory, but it also means kernel crash dumps are unavailable after a panic. That is a supportability trade-off, not a free optimisation.

The explicit `kdump` target disables `kdump-tools.service` when present and removes `crashkernel` tokens only from `GRUB_CMDLINE*` entries in `/etc/default/grub` and `/etc/default/grub.d/kdump-tools.cfg`, then runs `update-grub`. It does not edit arbitrary boot files. Already reserved memory returns only after reboot. Rollback restores the recorded files and service state, then updates GRUB again.

### ConnectX-7 networking diagnostics

Cluster measurements show generic TCP/BBR tuning is not the primary GB10 networking problem. Correct fabric design is:

- MTU 9000 on the ConnectX-7 data interfaces; MTU 1500 can collapse NCCL throughput to a few GB/s;
- both PCIe/RoCE rails where the design expects them;
- management traffic separated from the data plane;
- distinct subnets per rail;
- cable validation under heat/load, because a marginal cable can pass idle tests and fail when the GPU warms the NIC.

Changing MTU, netplan, routes, or rail subnets automatically can lock out SSH users and break clusters in topology-specific ways. The utility therefore implements read-only diagnostics in `status`/`doctor`: it lists mlx5 interfaces with MTU and operational state, warns when MTU differs from 9000, notes when only one mlx5 interface is visible, and exposes the kernel's RDMA/RoCE MTU rows where sysfs provides them. `kindling-spark-os` explains the relationship that motivates this visibility: RoCE uses the largest InfiniBand MTU that fits inside the Ethernet MTU minus encapsulation overhead, so an Ethernet 1500 MTU can leave RoCE at 1024 while the usual high-throughput configuration uses 4096 with a larger Ethernet MTU. Peer and switch consistency remain mandatory.

Newer adjacent evidence is intentionally not turned into automatic boot or driver policy. Christopher Owen's multi-node networking repository reports kernel `7.0.0-1019-nvidia` with `kho=off` as a prerequisite because `ibv_reg_mr` otherwise failed with ENOMEM under memory pressure in its test architecture. A separate production recipe reports avoiding the `610.43.02`/`7.0.0-1019-nvidia` combination and instead using `580.178.04`/`7.0.0-1025-nvidia`. Those statements are not necessarily contradictory — they concern different kernel handover, driver, topology, and workload combinations — but they are not a safe universal rule. `doctor` therefore surfaces a narrowly scoped validation note only when the machine is on the named 1019 kernel and RDMA devices exist; it never edits kernel command lines, installs kernels, or upgrades drivers.

`systemoptimiser` also classifies passive evidence as `standalone-or-unlinked`, `switchless-likely`, `switchless-possible`, `switched-likely`, or `unknown`. The heuristic uses link state, neighbour count, and point-to-point-sized subnets; it is deliberately conservative because a quiet switch can look like a direct cable. The result is surfaced in preflight and diagnostics, but it does not automatically rewrite MTU, routes, or netplan.

Sources:

- [eous/dgx-spark-tune](https://github.com/eous/dgx-spark-tune)
- [Techno Tim: Ubuntu Server on DGX Spark](https://technotim.com/posts/ubuntu-gb10/)
- [Marcin Junczys-Dowmunt: Recovering 4.1 GiB of RAM on NVIDIA DGX Spark](https://www.junczys.net/blog/recovering-4-1-gib-dgx-spark/)
- [sparkrun networking guide](https://sparkrun.dev/getting-started/networking/)
- [kernelsparks: DGX Spark cluster ports, cables, and topologies](https://kernelsparks.com/posts/dgx-spark-cluster-ports-cables-topologies/)
- [Kdurazzo dual-DGX Spark configuration guide](https://github.com/Kdurazzo/dual-dgx-spark-config-guide)
- [christopherowen/dgx-spark-networking](https://github.com/christopherowen/dgx-spark-networking)
- [kindlingai/kindling-spark-os](https://github.com/kindlingai/kindling-spark-os)
- [Reederey87 GLM production DGX Spark notes](https://github.com/Reederey87/glm53-flash-fp4-b12x-2x-dgx-spark)

## 9. Firmware and OS updates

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
| GPU driver | 580.178.04 |
| CUDA toolkit | 13.0.3 |
| Canonical kernel | 7.0.0-1019 |
| UEFI | 1.111.17 |
| Embedded Controller | 3.13.7 |
| USB PD | 0.5.25 |
| TPM | 7.516.1 |
| SoC | 2.158.15 |

Those versions apply to DGX Spark Founders Edition; NVIDIA explicitly warns that partner GB10 systems may not receive updates at the same time. Do not assume an ASUS, Dell, Lenovo, or other GB10 machine uses the same cadence or payload.

The utility keeps fwupd installed and exposes `fwupdmgr refresh` and `fwupdmgr upgrade` through `sudo systemoptimiser firmware`. It does not include firmware in `all`, because "apply every tuning" should not silently perform a firmware update.

Sources:

- [NVIDIA OS and Component Update Guide](https://docs.nvidia.com/dgx/dgx-spark/os-and-component-update.html)
- [NVIDIA DGX Spark release notes](https://docs.nvidia.com/dgx/dgx-spark/release-notes.html)
- [NVIDIA custom installation notes mentioning fwupdtool/fwupdmgr](https://docs.nvidia.com/dgx/dgx-spark/enterprise-custom-install.html)
- [fwupd upstream timer unit](https://github.com/fwupd/fwupd/blob/main/data/motd/fwupd-refresh.timer)
- [fwupd upstream refresh service](https://github.com/fwupd/fwupd/blob/main/data/motd/fwupd-refresh.service.in)

## 10. Considered and intentionally omitted

### Network sysctls and BBR

Some tuning projects enable BBR, larger socket buffers, and cluster-network tuning. Those are useful in some multi-node inference deployments but irrelevant or wrong for others. They are workload/network architecture changes, not day-one GB10 correctness fixes. The utility limits its built-in networking work to read-only ConnectX-7 diagnostics.

### GPU clock autotuning

Benchmarking every clock cap can find a machine-specific optimum, but a meaningful benchmark takes time, heats the machine, depends on the exact model and engine, and can still be invalidated by concurrency or ambient temperature. The utility exposes `--gpu` instead of pretending one benchmark fits every workload.

### Dedicated OOM killers and SSH/journald reservations

The `gb10-hardening` work suggests protecting critical login/service infrastructure and using a dedicated guard can help keep a box reachable. Its own documentation notes that successful tests used particular thresholds and that newer defaults need validation. This utility implements conservative kernel watermarks, critical-service memory/OOM protection, a pressure-aware watchdog, and optional configurable earlyoom backstop. It does not implement cgroup memory reservations or workload admission control. SSH is deliberately not OOM-protected because SSH-launched inference processes inherit the adjustment and can hide the real memory hog.

### Masking update-related services

Masking packagekit, fwupd, telemetry, or udisks2 can reduce background activity but also changes update and support behaviour. Masking is stronger than disabling and easier to forget. The conservative utility does not do it.

### Zswap/zram/swap/page-cluster design

Swap behaviour on a UMA GPU box is complicated. More swap can delay failure but increase thrashing; too little can make allocation failure sharper. Chiron Courseworks' swap-tuning project proposes a coherent experimental design: persistent 48 GiB swap, `vm.page-cluster=0` to avoid one-page-at-a-time readahead, zswap enabled with zstd and a small bounded pool, and cgroup `memory.reclaim` using `swappiness=max` for user-session anonymous memory. It is useful evidence that the community is converging on controlled reclaim rather than blind cache dropping, but it remains a single-project configuration with workload and latency trade-offs. NVIDIA has not published recommended values.

The utility exposes current swappiness, page-cluster, swap, and zswap state as read-only diagnostics. It does not resize swap, change page-cluster, redesign zswap, or apply user-cgroup reclaim policy automatically. Those are promising experimental/fleet-policy candidates, not universal one-click defaults.

### Experimental transparent-hugepage mode

`transparent_hugepage=never` is now exposed only as an explicit experimental `thp` target because it is immediately reversible and does not require a kernel or boot-configuration change. The hypothesis is that avoiding transparent hugepages may reduce fragmentation and allocation-pressure behaviour on some GB10 workloads. The strongest specific evidence is a measured 64 KiB-kernel DGX Spark write-up where `transparent_hugepage=never` reduced the recommended `vm.min_free_kbytes` from more than 6 GiB to roughly 45 MiB; that result does not automatically transfer to the stock 4 KiB kernel, and this target does not install the 64 KiB kernel. The trade-off is real: THP can reduce page-table overhead and improve large contiguous memory access, so disabling it can regress bandwidth-sensitive or otherwise well-behaved workloads. Evidence is workload-dependent rather than a universal AI-performance result, so the interface requires opt-in acknowledgement and tells users to benchmark before keeping it.

### Automatic 64 KiB kernel, memory-saver, and display-carveout reclaim

NVIDIA's 64 KiB kernel packages, Christopher Owen's patched `nvidia-uvm` memory saver, and display-carveout reclaim projects can each recover meaningful memory. They also carry kernel/module compatibility, Secure Boot signing, exact firmware-layout, bandwidth, or boot-failure risk. `kindling-spark-os` additionally documents a serious behavioural caveat: on its 64 KiB kernel stack, CUDA could hang while copying from a file-backed `mmap` to the GPU, leaving a stock vLLM load stuck before runtime-specific workarounds. That does not prove every 64 KiB kernel is broken, but it means a custom kernel must be validated with the exact loader/model/driver combination. These remain documented research leads, not automated targets in this utility. They may also overlap with the existing UEFI display-reservation strategy and should not be stacked without physical validation.

### CPU isolation, IRQ affinity, and automatic fan control

CPU isolation and IRQ affinity evidence conflicts: one guide favours keeping OS/IRQ work on efficiency cores, while another reports better tail latency when mlx5 IRQs are pinned to performance cores. Core numbering differs across machines and kernels. Fan control is firmware-dependent; current EC firmware can ignore it and older firmware reportedly has a dangerous zero-RPM failure mode. Neither is safe to automate without hardware validation.

## 11. CLI and TUI design practices

The interface follows these practical rules from established CLI guidance:

- Human-first defaults: common recommendations are preselected, but consequential choices state the trade-off before application.
- Prompt only for real choices: low-impact `time` and `storage` are baseline; clock caps, memory policy, EFI display memory, headless boot, services, and dashboard behaviour are explicit. Experimental techniques are progressively disclosed behind a separate clearly labelled menu instead of being mixed into stable recommendations.
- Never require prompting: `--yes`, `--skip`, `--keep-desktop`, `--keep-dashboard`, and the tuning value flags provide a complete noninteractive path.
- Detect interactivity: the TUI is used only when stdin/stdout are terminals; small terminals fall back to plain yes/no prompts; non-TTY use fails safely unless `--yes` is supplied. Application progress stays inside the TUI with indeterminate braille spinners, semantic step states, current cluster-host context, and bounded live output rather than dropping the user into raw command output.
- Make the irreversible point explicit: Enter opens a review of exact target hosts, selected steps, and principal warnings before mutation. During apply, the footer explains that Ctrl+C stops after the current step and invokes rollback handling.
- Avoid startup friction: trusted SSH peer discovery runs in the background, target-entry mistakes produce visible notices rather than silent failure, `?` opens key help, and bare `systemoptimiser` opens the same guided setup as `systemoptimiser setup`.
- Plain output remains useful: colour is optional and honours `NO_COLOR`; the underlying commands are simple, stable verbs (`setup`, `apply`, `status`, `undo`, `clean`, `firmware`).

Sources:

- [Linux kernel transparent hugepage documentation](https://www.kernel.org/doc/html/latest/admin-guide/mm/transhuge.html)
- [NVIDIA Grace performance tuning guide: huge pages](https://docs.nvidia.com/dccpu/grace-perf-tuning-guide/os-settings.html)
- [Measured DGX Spark 64 KiB kernel and THP memory-reclaim write-up](https://www.junczys.net/blog/recovering-4-1-gib-dgx-spark/)
- [Command Line Interface Guidelines](https://clig.dev/)
- [Vercel CLI design guidelines](https://vercel.com/design/cli)

## 12. Practical validation checklist

After applying the selected setup on a real GB10 machine:

```bash
systemoptimiser status
chronyc tracking
nvidia-smi
systemctl status dgxgb10-gpu.service --no-pager
systemctl status dgxgb10-cpu.service --no-pager
systemctl status earlyoom --no-pager
systemctl status dgxgb10-memory-watchdog.service --no-pager
systemctl cat NetworkManager.service systemd-resolved.service systemd-journald.service systemd-logind.service dbus.service 2>/dev/null | grep -A4 OOMScoreAdjust || true
udevadm test /sys/block/nvme0n1 2>&1 | grep read_ahead || true
cat /sys/block/nvme0n1/queue/read_ahead_kb
```

Then validate with the actual workload:

1. Record stock temperature, power, clock, prefill time, decode throughput, and load time.
2. Apply the cap.
3. Repeat the same workload with the same model, engine flags, context, concurrency, and ambient conditions.
4. Keep the cap only if its thermal/power benefit is worth the measured compute cost.
5. After a firmware or DGX OS update, recheck services and time synchronization because update machinery can re-enable units.
