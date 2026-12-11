<div align="center">
  <h1>⚡ DGX Spark / GB10 System Optimiser</h1>
  <p>
    <strong>by thewhitemage.</strong> · <strong>v0.3</strong><br>
    Tune NVIDIA DGX Spark and GB10 systems for more usable memory, lower thermals, and fewer background interruptions — in one guided, reversible setup.
  </p>
  <p>
    <a href="https://github.com/0xWhiteMage/DGX-Spark-GB10-SystemOptimiser/actions/workflows/test.yml"><img src="https://github.com/0xWhiteMage/DGX-Spark-GB10-SystemOptimiser/actions/workflows/test.yml/badge.svg" alt="CI"></a>
    <a href="https://github.com/0xWhiteMage/DGX-Spark-GB10-SystemOptimiser/tree/repobeagle"><img src="https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/0xWhiteMage/DGX-Spark-GB10-SystemOptimiser/repobeagle/badge.json" alt="RepoBeagle security scan"></a>
    <a href="README.md"><img src="https://img.shields.io/badge/version-v0.3-111111?style=for-the-badge" alt="Version"></a>
    <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-green?style=for-the-badge" alt="License: MIT"></a>
    <a href="sparktuner"><img src="https://img.shields.io/badge/python-stdlib%20only-blue?style=for-the-badge&logo=python&logoColor=white" alt="Python stdlib"></a>
  </p>
  <p>
    <a href="https://0xwhitemage.github.io/"><img src="https://img.shields.io/badge/Website-0xwhitemage.github.io-111111?style=for-the-badge&logo=googlechrome&logoColor=white" alt="Website"></a>
    <a href="https://x.com/0xWhiteMage"><img src="https://img.shields.io/badge/X-@0xWhiteMage-000000?style=for-the-badge&logo=x&logoColor=white" alt="X"></a>
    <a href="https://huggingface.co/0xWhiteMage"><img src="https://img.shields.io/badge/Hugging%20Face-Models%20%26%20Weights-FFD21E?style=for-the-badge&logo=huggingface&logoColor=black" alt="Hugging Face"></a>
    <a href="https://modelscope.ai/organization/WhiteMage"><img src="https://img.shields.io/badge/ModelScope-Models%20%26%20Weights-2563EB?style=for-the-badge" alt="ModelScope"></a>
    <a href="https://ko-fi.com/0xwhitemage"><img src="https://img.shields.io/badge/Ko--fi-Support%20the%20work-FF5E5B?style=for-the-badge&logo=ko-fi&logoColor=white" alt="Ko-fi"></a>
    <a href="mailto:mage@kearugalabs.com"><img src="https://img.shields.io/badge/Email-mage%40kearugalabs.com-444444?style=for-the-badge&logo=maildotru&logoColor=white" alt="Email"></a>
  </p>
  <p>
    <a href="#what-you-get">Benefits</a> ·
    <a href="#quick-start">Quick start</a> ·
    <a href="#safety-first">Safety</a> ·
    <a href="#guided-tui">TUI</a> ·
    <a href="#linux-and-ssh-targets">SSH</a> ·
    <a href="#verify-with-an-agent-first">Agent audit</a> ·
    <a href="#tuning-reference">Reference</a> ·
    <a href="#restore-or-uncap">Restore</a>
  </p>
</div>

---

<p align="center">
  <img src="docs/screenshots/tui-usage.gif" width="88%" alt="guided DGX Spark and GB10 optimisation demo">
</p>
<p align="center">
  <sub>Tune for a cooler, cleaner Spark: target by IP, choose the trade-offs, watch each step, and revert anytime.</sub>
</p>
<details>
<summary>View the compact 80×24 layout</summary>
<p align="center">
  <img src="docs/screenshots/tui-compact.png" width="82%" alt="compact guided TUI layout">
</p>
</details>

<a id="what-you-get"></a>

## ✨ What you get

| You want | This utility gives you |
| --- | --- |
| 🚀 A faster path to a tuned Spark | One guided setup instead of copying commands from scattered posts. |
| 🧠 More memory headroom | Headless boot and a 0.5 GB display reservation; a production eight-Spark baseline measured about +2.0 GiB versus the stock desktop setup, with steadier memory watermarks on top. |
| 🌡️ Lower heat and wasted power | Balanced 2200 MHz GPU / 3000 MHz P-core caps, with 1800 MHz available for maximum efficiency and `uncapped` always available. |
| 🧹 Fewer background services | Safe reduction of idle desktop, dashboard update-check, and snap refresh services without purging packages. |
| 📦 Easier large-model loading | Persistent NVMe read-ahead, memory reserves, and earlyoom protection for memory-pressure spikes. |
| 🌐 Control across your network | Run locally or target a Spark by name/IP over SSH with keys, agent, or optional password authentication. |
| 🛟 Confidence to experiment | Dry-run mode, visible trade-offs, live in-TUI progress, safe value bounds, `uncapped`, and best-effort `reset`. |
| 🩺 Health checks | `sparktuner status` and `sparktuner doctor` report GPU throttle reasons, EC/UEFI versions, CPPC mode, fan state, memory accounting, OOM-killer conflicts, and competing tuners. |
| 🧱 Optional hardening | Opt-in `protect` drop-ins keep SSH and journald reachable, and `driver --coherent-mode numa` is available for the CDMM weight-loading stall. Neither is part of `setup`. |

Evidence, measurements, exclusions, and source links live in [docs/research.md](docs/research.md).

<a id="quick-start"></a>

## 🚀 Quick start

> **Target machine:** Linux DGX Spark or GB10. Windows is not a tuning target.

```bash
git clone https://github.com/0xWhiteMage/DGX-Spark-GB10-SystemOptimiser.git
cd DGX-Spark-GB10-SystemOptimiser

# 1. Inspect the exact plan first. Nothing is written.
./sparktuner setup --dry-run --yes

# 2. Install and open the guided optimiser.
sudo ./install.sh
sudo sparktuner setup
```

Prefer automation?

```bash
sudo sparktuner setup --yes                              # accept recommendations
sudo sparktuner setup --yes --skip headless,services     # customise noninteractively
```

`sparktweak` and `dgxgb10tweak` remain compatibility aliases; `sparktuner` is the primary command.

Interactive setup opens with a brief branded update check against the GitHub `main` commit. If the installed build differs, it asks before downloading, syntax-checking, and installing the update. Noninteractive `--yes` and dry runs skip it; use `--no-update-check` or `SPARKTUNER_NO_UPDATE_CHECK=1` to opt out.

<a id="safety-first"></a>

## 🛡️ Safety first

This utility is designed to tune, not damage. The guardrails are:

| Guardrail | What it means |
| --- | --- |
| ✅ Dry run first | `--dry-run` prints the plan without writing changes. |
| ✅ Explicit high-impact choices | Headless boot, services, display memory, CPU/GPU, memory, and earlyoom are selectable; only `time` and `storage` are baseline. |
| ✅ Bounded values | CPU, GPU, memory, watermark, read-ahead, display, and service modes are validated before any mutation. |
| ✅ No package purges | Services are disabled, not masked; desktop packages are never removed. |
| ✅ Firmware separated | Firmware is never part of `setup`; it requires a deliberate command. |
| ✅ Rollback state | First-observed values are stored owner-only in `/var/lib/dgxgb10tweak/state.json`. |
| ✅ Interrupt rollback | Ctrl+C during apply attempts to undo the interrupted invocation before exiting. |
| ✅ Uncapped presets | CPU and GPU can be returned to an uncapped state from the same TUI/CLI. |
| ✅ EFI care | Display-request immutable flags are restored after writing; the tweak skips firmware that does not expose the DGX display variables. |
| ✅ Firmware-aware headless | The tool checks for a loaded fan-control module without its daemon before switching to `multi-user.target`. |
| ✅ Optional extras stay optional | `protect`, `driver`, and `cppc` are manual targets; `setup` never applies them. |
| ✅ Remote cleanup | Remote copies are temporary and deleted after use. |
| ✅ Static safety scan | RepoBeagle scans pushes to `main` and publishes a signed report/badge. |
| ✅ Consent-based updates | Update checks are interactive-only, use the official GitHub repo, syntax-check the downloaded executable, and never install without approval. |
| ✅ No telemetry | The utility does not collect analytics or upload local system data; see [PRIVACY.md](PRIVACY.md). |

Still read the trade-offs. `headless`, service reduction, earlyoom, firmware, and display memory can change how you access or update the machine.

<a id="guided-tui"></a>

## 🖥️ Guided TUI

On a normal terminal, `setup` opens the TUI:

| Key | Action |
| --- | --- |
| ↑ / ↓ | Move through recommendations |
| ← / → | Tune CPU, GPU, memory, display, or service values |
| Space | Toggle a recommendation |
| `t` | Cycle detected SSH GB10 targets |
| `i` | Type a host, `user@host`, bare IP, or `local` |
| Enter | Apply the visible selection |
| `q` | Quit before mutation |

Bare IPs are checked for SSH before prompting for a username/password. Applying stays inside the TUI: an indeterminate spinner, per-step status, and bounded live output replace the raw shell drop. Colour is used sparingly for hierarchy and state. Small terminals fall back to plain yes/no prompts with the same choices.

<a id="linux-and-ssh-targets"></a>

## 🌐 Linux and SSH targets

Run as your normal user for remote control so OpenSSH uses your keys/agent, not root's:

```bash
sparktuner setup --host user@dgx-spark
sparktuner status --host user@dgx-spark

# Bare IP: checks port 22, then uses --ssh-user or your current username.
sparktuner setup --host 192.168.1.20 --ssh-user nvidia

# Optional password auth; the password is prompted hidden, never a CLI argument.
sparktuner setup --host 192.168.1.20 --ssh-user nvidia --ssh-password
```

Password mode requires `sshpass` on the controller only (`sudo apt install sshpass` on Ubuntu). The password is not written to disk, shell history, logs, or the remote copy. Blank password uses keys/agent. Bare-IP detection uses standard SSH port 22 and warns rather than blocking valid SSH-config custom ports.

Remote mode copies `sparktuner` to a temporary file, runs the selected command there with `sudo`, then deletes the copy. In the TUI it uses non-interactive sudo for key auth, or the entered SSH password as the sudo password. If those differ, run a normal non-TUI apply so sudo can prompt.

<a id="verify-with-an-agent-first"></a>

## 🤖 Verify with an agent first

If you do not want to install or run the executable directly, give the whole repository to your coding agent and ask it to follow [AGENTS.md](AGENTS.md). Copy this prompt:

```text
Audit https://github.com/0xWhiteMage/DGX-Spark-GB10-SystemOptimiser as a safety review before I use it on my DGX Spark/GB10. Read AGENTS.md and the whole repository. Inventory every system change and network/SSH operation, check for malicious intent or hidden behaviour, compare the implementation with the documentation and rollback claims, and explain the benefits, trade-offs, reboot requirements, and risks in plain language. Run only read-only/local validation. Do not install or apply anything until I explicitly approve the exact plan.
```

The agent should stop after verification unless you explicitly approve an apply plan. This path does not require installing `sparktuner`.

## 📋 Commands

| Command | Meaning |
| --- | --- |
| `sparktuner status` | Read-only status report; add `--host user@spark` for SSH. |
| `sparktuner doctor` | Read-only GPU throttle, firmware, memory, CPPC, fan, and OOM diagnostics. |
| `sudo sparktuner setup` | Open the guided TUI and apply the chosen setup. |
| `sudo sparktuner apply cpu gpu` | Apply only selected tweaks. |
| `sudo sparktuner apply protect` | Add opt-in memory protection for SSH, journald, and user.slice. |
| `sudo sparktuner apply driver --coherent-mode numa` | Opt-in driver coherent-memory mode; reboot required. |
| `sudo sparktuner apply cppc` | Enable CPPC autonomous selection only when the kernel exposes it and reports `N`. |
| `sudo sparktuner reset cpu` | Restore the recorded original CPU values. |
| `sudo sparktuner clean` | Drop caches and compact memory once. |
| `sudo sparktuner undo` | Best-effort rollback of the setup. |
| `sudo sparktuner firmware` | Refresh and apply LVFS firmware updates. |

`reset`, `undo`, and `revert` are aliases. Remote rollback is available with `--host`, for example `sparktuner reset cpu --host user@spark`.

<a id="tuning-reference"></a>

## 🎛️ Tuning reference

| Tweak | Setup choice | Default | What it does | Customise / restore |
| --- | --- | --- | --- | --- |
| `time` | automatic baseline | chrony, no `rtcsync` | Keeps NTP time but stops the kernel's periodic EFI RTC write associated with the GB10 clock-latch investigation. | `reset time` |
| `storage` | automatic baseline | root disk, 8192 KiB | Raises sequential read-ahead and persists it through udev. | `--disk nvme0n1 --readahead 8192`; `reset storage` |
| `cpu` | asked | `3000` MHz, `schedutil` | Caps only Cortex-X925 P-core policies; E-cores are not capped. | `--cpu 3000`, `--cpu uncapped`; `reset cpu` |
| `gpu` | asked | `2200` MHz | Applies `nvidia-smi -lgc 0,2200` now and at boot. | `--gpu 1800`, `--gpu uncapped`; `reset gpu` |
| `memory` | asked | 512 MiB floor, watermark 100, boost off | Gives kswapd a larger, steadier free-memory reserve for sudden unified-memory GPU allocations. Larger 4096 MiB/scale 300 presets are available with an explicit memory-cost warning. | `--min-free-mb 512 --watermark 100`; `reset memory` |
| `oom` | asked | 5% TERM / 3% KILL | Installs earlyoom as a last-line defence. Existing `--prefer`/`--avoid` flags are preserved when shell-safe and protected by default; unsafe values are refused so the user can edit the file manually. | edit `/etc/default/earlyoom`; `reset oom` |
| `display` | asked | `0.5` GB headless / `auto` desktop | Requests the UEFI display reservation. Skips firmware without `NvidiaDispFrm*` variables; Auto is available on OTA2610+. Applies at next boot. | `--display auto` or `--display 0.5`; `reset display` + reboot |
| `headless` | asked | `multi-user.target` | Boots without starting the desktop; packages remain installed. Blocks if a loaded fan-control module has no active daemon unless `--force`. | `--keep-desktop`; `reset headless` + reboot |
| `services` | asked | `standard` | Disables unused desktop/background services and schedules firmware metadata refresh. | `--services basic\|standard\|extended`; `reset services` |
| `protect` | manual only | off | Adds `MemoryMin`/`CPUWeight`/`IOWeight` drop-ins for SSH and journald and `MemoryLow` for `user.slice`. | `--protect-oom-score`; `reset protect` |
| `driver` | manual only | off | Writes `NVreg_CoherentGPUMemoryMode=numa` for the CDMM weight-loading stall; `--coherent-mode driver` removes the managed file and returns to stock CDMM. | `--coherent-mode numa\|driver`; `reset driver` + reboot |
| `cppc` | manual only | off | Enables `cppc_cpufreq auto_sel_mode=1` only on kernels that expose the knob and report `N`. | `reset cppc` + reboot |
| `firmware` | manual only | manual | Runs `fwupdmgr refresh` and `fwupdmgr upgrade`. | no rollback |
| `clean` | manual only | manual | Drops caches and compacts memory once before a large load. | no persistent change |

## ↔️ Value presets and safe ranges

TUI ←/→ presets:

| Setting | Presets | Recommended | Stock / maximum |
| --- | --- | --- | --- |
| CPU P-core cap | 2808 / 3000 / 3200 / 3400 / 3900 MHz / Uncapped | 3000 MHz | Uncapped |
| GPU clock cap | 1800 / 2000 / 2200 / 2400 / 2600 / 3003 MHz / Uncapped | 2200 MHz | Uncapped |
| Memory reserve | 256 / 512 / 1024 / 2048 / 4096 MiB | 512 MiB | 4096 MiB preset |
| Display memory | Auto / 0.5 / 1 / 2 / 4 GB | 0.5 GB headless / Auto desktop | Auto |
| Service reduction | basic / standard / extended | standard | basic |

CLI safety bounds:

| Value | Accepted range |
| --- | --- |
| CPU | 1378–3900 MHz; below 2808 requires `--force`; or `uncapped` |
| GPU | 1800–3003 MHz, or `uncapped` |
| Memory floor | 128–4096 MiB |
| Watermark | 10–500 |
| Read-ahead | 128–32768 KiB |
| Firmware refresh time | HH:MM, or `vendor` |
| Display | `auto`, `0.5`, `1`, `2`, or `4` GB |

The highest MHz entries are still caps. `uncapped` is the true stock clock-ceiling removal; firmware, power, and thermal limits still apply. A 4096 MiB memory floor with watermark scale 300 is intentionally high-cost: it can reserve roughly 8–12 GiB of watermark headroom on a 128 GB Spark.

<a id="restore-or-uncap"></a>

## ↩️ Restore or uncap

Fast clock restoration:

```bash
# Remove CPU/GPU caps and their persistent units.
sudo sparktuner apply cpu --cpu uncapped
sudo sparktuner apply gpu --gpu uncapped

# Restore the first values observed before sparktuner changed them.
sudo sparktuner reset cpu
sudo sparktuner reset gpu

# Remote rollback.
sparktuner reset cpu gpu --host user@spark
```

`uncapped` removes artificial clock ceilings. It does not change the CPU governor; use `reset cpu` to restore the recorded original frequency and governor values. Rollback is best-effort because packages installed by apt remain installed and firmware cannot be rolled back.

| Tweak | Restore command | Notes |
| --- | --- | --- |
| `time` | `sudo sparktuner reset time` | Restores chrony config and prior time-service state. |
| `storage` | `sudo sparktuner reset storage` | Removes the udev rule and restores recorded read-ahead. |
| `cpu` | `sudo sparktuner reset cpu` | Restores recorded scaling min/max/governor values. |
| `gpu` | `sudo sparktuner reset gpu` | Resets locked GPU clocks and removes the persistent unit. |
| `memory` | `sudo sparktuner reset memory` | Removes the sysctl file and restores recorded values. |
| `oom` | `sudo sparktuner reset oom` | Restores the prior earlyoom config/service state; package remains installed. |
| `display` | `sudo sparktuner reset display` | Requests the recorded display mode; reboot required. |
| `headless` | `sudo sparktuner reset headless` | Restores the prior default boot target; reboot required. |
| `services` | `sudo sparktuner reset services` | Re-enables/starts previously enabled/active services and restores the prior fwupd refresh schedule. |
| `protect` | `sudo sparktuner reset protect` | Removes the recorded systemd drop-ins and reloads systemd. |
| `driver` | `sudo sparktuner reset driver` | Restores the prior modprobe file and regenerates initramfs; reboot required. |
| `cppc` | `sudo sparktuner reset cppc` | Restores the prior cppc modprobe file and regenerates initramfs; reboot required. |

## 🧰 Common customizations

```bash
# Everything, but keep the graphical desktop and DGX Dashboard.
sudo sparktuner setup --keep-desktop --keep-dashboard

# Everything except memory watermarks and service disabling.
sudo sparktuner setup --skip memory,services

# Lower-power GPU cap, custom model disk, and explicit CPU cap.
sudo sparktuner setup --gpu 2000 --cpu 3000 --disk nvme0n1

# Move the daily firmware-metadata refresh to 07:30.
sudo sparktuner setup --firmware-refresh-time 07:30

# Apply or reapply only one thing.
sudo sparktuner apply cpu
sudo sparktuner apply gpu --gpu 2200

# Optional: keep SSH/journald reachable under memory pressure.
sudo sparktuner apply protect

# Optional: switch the NVIDIA driver to NUMA coherent mode for CDMM load stalls.
sudo sparktuner apply driver --coherent-mode numa
```

Service modes:

| Mode | Services disabled when installed |
| --- | --- |
| `basic` | Bluetooth, CUPS, cups-browsed, cups.path, snapd core, and snap repair timer |
| `standard` | `basic` plus DGX Dashboard and dashboard-admin |
| `extended` | `standard` plus avahi, ModemManager, apport, and GNOME remote desktop |

`extended` intentionally avoids boot/storage/logging-critical services such as multipathd and rsyslog.

`fwupd-refresh.timer` is kept enabled so firmware metadata does not become stale. It is already a non-resident systemd timer: it starts a `Type=oneshot` refresh service, which exits after checking. The optimiser schedules that timer daily at 06:00 by default; use `--firmware-refresh-time HH:MM` to choose the local time or `--firmware-refresh-time vendor` to keep the distro schedule.

## 🔁 What needs a reboot?

- `display`: UEFI consumes the request and applies it at the next boot.
- `headless`: takes effect at the next boot.
- `driver` and `cppc`: modprobe/initramfs changes take effect at the next boot.
- firmware updates: follow the update instructions; usually reboot.

```bash
sudo reboot
sparktuner status
```

## 🧯 Firmware, cache cleaning, and caveats

<details>
<summary><strong>Firmware and OS updates</strong></summary>

NVIDIA's manual DGX Spark Founders Edition path is:

```bash
sudo apt update
sudo apt dist-upgrade
sudo fwupdmgr refresh
sudo fwupdmgr upgrade
sudo reboot
```

`sudo sparktuner firmware` covers only the two `fwupdmgr` commands. Firmware is never part of `setup`, because OEM GB10 systems may use different channels and firmware rollback is outside this tool's scope.

</details>

<details>
<summary><strong>Cache cleaning</strong></summary>

Before loading a very large model:

```bash
sudo sparktuner clean
```

This performs `sync`, writes `3` to `drop_caches`, and requests memory compaction. It can stall the machine and is not a recurring timer.

</details>

Important caveats:

- `setup` is server-oriented and includes `headless` plus service disabling. Use `--keep-desktop` or `--skip` if that is not what you want.
- The 2200 MHz GPU default is the recommended balance of throughput, power, and heat. Choose 1800–2000 MHz for maximum efficiency when some prefill slowdown is acceptable, or higher/`uncapped` when compute throughput matters most.
- The 3000 MHz CPU default is the community P-core efficiency point. E-cores are deliberately not capped.
- earlyoom is not a complete unified-memory watchdog; NVIDIA driver allocations can distort the memory accounting it uses. `protect` and a dedicated guard are separate, opt-in mitigations.
- Larger read-ahead helps sequential eager/no-mmap model loads. It does not fix mmap page-fault overhead.
- Do not purge the desktop as a substitute for headless boot; package dependency cascades can remove Spark platform packages.
- `driver --coherent-mode numa` addresses the reported CDMM weight-loading stall, but NVIDIA guidance splits between NUMA for HPC unified-memory apps and CDMM for some containerized workloads. Test your workload and reboot.
- DGX OS 7.5 could report full CPU frequencies while delivering the floor; DGX OS 7.6 sets `cppc_cpufreq auto_sel_mode=1`. `status` reports the current mode; `apply cppc` refuses when the kernel does not expose the knob.
- October 2026 EC 3.13.7 fans ramp late in headless mode, and third-party fan overrides changed. Do not load a fan-control module without its daemon; `apply headless` blocks that case unless `--force` is used.
- Firmware/OTA updates can re-enable disabled services; run `sparktuner status` after major updates.
- If a machine is already in the GB10 low-clock/EC latched state, the chrony tweak does not clear it. Shut down, remove AC power for one to five minutes, boot, then apply `time`. `sparktuner doctor` flags the P0 low-clock symptom.

## 🙏 Optimisation credits

This utility packages community research; it does not claim those discoveries as its own. X handles are linked only when confirmed. Where no individual is publicly known, the source project or documentation is credited instead.

| Optimisation | Credit | Primary sources |
| --- | --- | --- |
| Stuck clock fix: chrony without `rtcsync` | Christopher Owen ([@christopherowen](https://x.com/christopherowen)) | [EC-mailbox root-cause post](https://forums.developer.nvidia.com/t/stuck-gpu-clock-on-gb10-500-850-mhz-traced-to-a-clock-write-in-the-ec-mailbox-workaround-and-firmware-request/391208) · [spark-ds41f time-sync PR](https://github.com/christopherowen/spark-ds41f/pull/1364) |
| GPU clock cap | Aleksandar Grbic | [gb10-clock-cap](https://github.com/agjs/gb10-clock-cap) |
| CPU P-core cap | trevtravtrev† · jetspark | [trevtravtrev/sparktuner](https://github.com/trevtravtrev/sparktuner) · [Let's optimize DGX Spark](https://forums.developer.nvidia.com/t/lets-optimize-dgx-spark/387929) |
| Unified-memory watermarks | Adithya Rajendran · al-engr production operators | [gb10-hardening](https://github.com/Adithya-Rajendran/gb10-hardening) · [memory-pressure analysis](https://adithya-rajendran.com/blog/dgx-spark-unified-memory-oom-hardening) · [DGX Spark — How We Run Them](https://al-engr.com/dgx-spark-how-we-run-them.html) |
| earlyoom memory-pressure guard | Adithya Rajendran · Shahizat | [gb10-hardening](https://github.com/Adithya-Rajendran/gb10-hardening) · [Mitigating OOM freezes](https://forums.developer.nvidia.com/t/mitigating-oom-system-freezes-on-uma-based-single-board-computers/362769) |
| Service memory protection (`protect`) | Adithya Rajendran | [gb10-hardening](https://github.com/Adithya-Rajendran/gb10-hardening) |
| CDMM/NUMA weight-loading fix (`driver`) | NVIDIA forum community | [CDMM weight-loading thread](https://forums.developer.nvidia.com/t/dgx-spark-gb10-cdmm-driver-mode-stalls-weight-loading-at-22-mb-s-nvreg-coherentgpumemorymode-numa-fixes-it/389131) |
| CPPC frequency-floor diagnosis | knapcio · DGX OS 7.6 release notes | [GLM-5.3 TP4 issue](https://github.com/knapcio/GLM-5.3-Flash-4x-DGX-Spark-TP4/issues/7) |
| GPU throttle diagnostics (`doctor`) | parallelArchitect | [spark-gpu-throttle-check](https://github.com/parallelArchitect/spark-gpu-throttle-check) |
| EC fan/headless warning | tenhkspark | [dgx-spark-fan-tuning](https://github.com/tenhkspark/dgx-spark-fan-tuning) |
| Dynamic display reservation | NVIDIA | [October 2026 release notes](https://forums.developer.nvidia.com/t/dgx-spark-software-updates-october-2026-release/386341) |
| Display memory reservation | NVIDIA documentation · al-engr production operators | [DGX Spark UEFI settings](https://docs.nvidia.com/dgx/dgx-spark/uefi-settings.html) · [DGX Spark — How We Run Them](https://al-engr.com/dgx-spark-how-we-run-them.html) |
| NVMe read-ahead 8192 | sumitg, NVIDIA forum | [Slow mmap/model-loading thread, post 11](https://forums.developer.nvidia.com/t/very-slow-mmap-on-dgx-spark-that-affects-model-loading-questions-to-nvidia/349886/11) |
| Headless boot and idle-service reduction | jetspark · Techno Tim ([@TechnoTimLive](https://x.com/TechnoTimLive)) · Sggin1 | [Let's optimize DGX Spark](https://forums.developer.nvidia.com/t/lets-optimize-dgx-spark/387929) · [Ubuntu Server on DGX Spark](https://technotim.com/posts/ubuntu-gb10/) · [Memory creep on DGX Spark](https://forums.developer.nvidia.com/t/memory-creep-on-dgx-spark-where-your-128-gb-actually-goes-and-how-to-stop-it/364886) |
| Clean memory: cache drop and compaction | Christopher Owen ([@christopherowen](https://x.com/christopherowen)) | [spark-ds41f](https://github.com/christopherowen/spark-ds41f) |
| Firmware metadata refresh scheduling | Peter Morris ([@MrPeterLMorris](https://x.com/MrPeterLMorris)) | Community scheduling feedback |
| Firmware update path | NVIDIA | [OS and Component Update Guide](https://docs.nvidia.com/dgx/dgx-spark/os-and-component-update.html) · [DGX Spark release notes](https://docs.nvidia.com/dgx/dgx-spark/release-notes.html) |

† The `trevtravtrev` X account appears likely to belong to the sparktuner author, but that attribution is not confirmed, so only the GitHub source is linked.

## 🧪 Development

```bash
python3 -m py_compile sparktuner
python3 -m unittest discover -s tests -v
./sparktuner setup --dry-run --yes --allow-non-gb10
./sparktuner apply protect --dry-run --allow-non-gb10
./sparktuner apply driver --coherent-mode numa --dry-run --allow-non-gb10
./sparktuner doctor
```

Evidence, measurements, exclusions, and source links: [docs/research.md](docs/research.md).

---

<div align="center">
<strong>DGX Spark / GB10 System Optimiser</strong> · <a href="https://x.com/0xWhiteMage">@0xWhiteMage</a> · <a href="https://kearugalabs.com">KearugaLabs</a> · <a href="mailto:mage@kearugalabs.com">mage@kearugalabs.com</a><br>
Community tooling, not an NVIDIA-supported product.
</div>
