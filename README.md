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
    <a href="#whats-new-v03">New in v0.3</a> ·
    <a href="#quick-start">Quick start</a> ·
    <a href="#safety-first">Safety</a> ·
    <a href="SECURITY.md">Security</a> ·
    <a href="#guided-tui">TUI</a> ·
    <a href="#linux-and-ssh-targets">SSH</a> ·
    <a href="#verify-with-an-agent-first">Agent audit</a> ·
    <a href="#tuning-reference">Reference</a> ·
    <a href="#restore-or-uncap">Restore</a> ·
    <a href="#release-notes">Release notes</a>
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
| 📦 Easier large-model loading | Persistent NVMe read-ahead, memory reserves, fragmentation compaction, and an optional UMA-aware memory-pressure guard. |
| 🌐 Control across your network | Run locally or target a Spark by name/IP over SSH with keys, agent, or optional password authentication; existing SSH host-key trust is required for safety. |
| 🛟 Confidence to experiment | Dry-run mode, visible trade-offs, live in-TUI progress, safe value bounds, `uncapped`, and best-effort `reset`. |

Evidence, measurements, exclusions, and source links live in [docs/research.md](docs/research.md).

<a id="whats-new-v03"></a>

## 🆕 What is new in v0.3

> **Status:** v0.3 is the release candidate on the `v0.3` integration branch, and release-candidate builds report `v0.3`. `main` remains v0.2 until the v0.3 release PR is approved; no v0.3.x patch tags are cut while the milestone is unmerged. Physical GB10 and multi-Spark validation is still limited; the consolidated notes and hardware-validation status are in [CHANGELOG.md](CHANGELOG.md#03---unreleased).

| Area | What changes in v0.3 | Why it helps |
| --- | --- | --- |
| 🧠 Unified-memory protection | A non-lethal pressure/fragmentation watchdog is the default memory guard; `oom` becomes explicit opt-in and can enable guarded victim selection with NVML attribution. | Large-model memory pressure is handled more carefully than by a RAM-only earlyoom rule. |
| 🧯 earlyoom rebalanced | earlyoom is a configurable conventional-memory backstop, with swap-aware 3 GiB TERM / 1.5 GiB KILL defaults and preservation of safe user configuration. | Existing administrator customisations are respected without restoring the unsafe fixed v0.2 policy. |
| 🔍 Preflight detection | Every apply reports OS/kernel/DGX/driver/firmware capability, ConnectX topology, display EFI support, fan state, and CPPC capability before mutation. | The optimiser adapts to the machine instead of assuming every GB10 system is identical. |
| 🩺 `doctor` | New read-only health diagnostics cover GPU throttle symptoms, firmware/fans, memory pressure, OOM conflicts, display support, network fabric warnings, NVIDIA kernel/userspace driver mismatches, recent Xid/fallen-off-bus/GSP log evidence, CPPC delivered-frequency samples, cgroup `dmem` containment visibility, core-dump readiness, and detected Basalt/Qwen4 experimental-prefill guidance. | One command explains common Spark problems before users tune or reboot. |
| 🌐 One-shot multi-Spark apply | `sparktuner cluster` detects trusted GB10 SSH peers; `apply --cluster` or `--hosts` green-lights every target first, then applies the same reviewed plan without installing the utility permanently on peers. | Multi-Spark users can reproduce a setup in one shot while keeping trust and failure handling explicit. |
| 🧰 Optional hardware workarounds | New explicit `protect`, `driver --coherent-mode`, and `cppc` targets are available outside the default setup. | Advanced users can evaluate firmware/driver-specific fixes without making them universal defaults. |
| 🛡️ Hardware guards | Display memory writes are skipped when firmware lacks the EFI variables; headless mode warns/refuses unmanaged fan-control states; competing tuners are surfaced. | Risky optimisations fail closed or make the trade-off visible. |
| 🖥️ Lower-friction TUI | Bare `sparktuner` opens guided setup, trusted-peer discovery is nonblocking, Enter opens a final exact-target review, `?` shows key help, and apply progress identifies the current cluster host. | Users can understand and correct the plan before anything is written. |
| 🐳 Runtime hardening | Optional Docker, Wi-Fi power-save, NVIDIA persistence, kdump, and ConnectX diagnostics round out the v0.3 target set. | Common production hardening steps are reversible and deliberately opt-in. |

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
# Bare `sudo sparktuner` opens the same guided setup.
```

Prefer automation?

```bash
sudo sparktuner setup --yes                              # accept recommendations
sudo sparktuner setup --yes --skip headless,services     # customise noninteractively
```

`sparktweak` and `dgxgb10tweak` remain compatibility aliases; `sparktuner` is the primary command.

Interactive stable builds open with a brief branded update check against the GitHub `main` commit. If the installed build differs, they ask before downloading the exact approved commit, syntax-checking it, and installing it transactionally. Update payloads are not cryptographically signed yet because no maintainer release-signing key exists; use a manual verified checkout if you require that stronger supply-chain guarantee. Builds installed from a non-`main` branch are treated as development/validated-release checkouts rather than downgraded to `main`. Noninteractive `--yes` and dry runs skip the check; use `--no-update-check` or `SPARKTUNER_NO_UPDATE_CHECK=1` to opt out.

<a id="safety-first"></a>

## 🛡️ Safety first

This utility is designed to tune, not damage. The guardrails are:

| Guardrail | What it means |
| --- | --- |
| ✅ Dry run first | `--dry-run` prints the plan without writing changes. |
| ✅ Explicit high-impact choices | Headless boot, idle-service reduction, DGX Dashboard disabling, and the OOM guard default off in guided mode; CPU/GPU, memory, and display remain selectable. Only `time` and `storage` are baseline. |
| ✅ Bounded values | CPU, GPU, memory, watermark, read-ahead, display, and service modes are validated before any mutation. |
| ✅ No package purges | Services are disabled, not masked; desktop packages are never removed. |
| ✅ Firmware separated | Firmware is never part of `setup`; it requires a deliberate command. |
| ✅ Rollback state | First-observed values and managed configuration snapshots are stored owner-only in `/var/lib/dgxgb10tweak/state.json` so rollback can restore them. |
| ✅ Interrupt rollback | Ctrl+C during apply attempts to undo the interrupted invocation before exiting; completed cluster peers are rolled back best-effort after a later host fails. |
| ✅ Uncapped presets | CPU and GPU can be returned to an uncapped state from the same TUI/CLI. |
| ✅ EFI care | Display-request immutable flags are restored after writing. |
| ✅ Remote cleanup | Remote copies are temporary and deleted after use. |
| ✅ Static safety scan | RepoBeagle scans `main`, `v0.3`, tags, and pull requests, then publishes a signed report/badge. |
| ✅ Consent-based updates | Stable interactive builds check the official GitHub repo, syntax-check the downloaded executable, and never install without approval. Development builds skip that check. |
| ✅ Strict SSH trust | Existing host keys are required; unknown/changed keys produce recovery instructions instead of being silently trusted. |
| ✅ Security reporting | Vulnerability reporting and supply-chain notes are documented in [SECURITY.md](SECURITY.md). |
| ✅ No telemetry | The utility does not collect analytics or upload local system data; see [PRIVACY.md](PRIVACY.md). |

Still read the trade-offs. `headless`, service reduction, the OOM guard, firmware, and display memory can change how you access or update the machine.

<a id="guided-tui"></a>

## 🖥️ Guided TUI

On a normal terminal, `setup` opens the TUI:

| Key | Action |
| --- | --- |
| ↑ / ↓ | Move through recommendations |
| ← / → | Tune CPU, GPU, memory, OOM policy, display, or service values |
| Space | Toggle a recommendation |
| `t` | Cycle detected SSH GB10 targets |
| `c` | Toggle cluster mode using trusted discovered peers and/or typed hosts |
| `i` | Type one host, a comma-separated host/IP list, or `local` |
| `v` | Set or clear an optional SSH relay/bastion host |
| `p` | Set or clear a remote sudo password for key-authenticated SSH |
| `L` | Include or exclude this machine in cluster mode |
| `?` | Open the in-TUI key help |
| Enter | Review the exact target(s), warnings, and selected steps before applying |
| `q` | Quit before mutation |

Values marked `rec` are the research-backed default recommendation: 3000 MHz P-cores, 2200 MHz GPU, 512 MiB/watermark 100 memory reserve, and Auto display memory for desktop use or 0.5 GB for headless use. High-impact rows remain optional; when Idle Services is deliberately enabled, its detail copy identifies Standard as the balanced recommendation.

Trusted SSH peer discovery runs in the background, so the menu opens immediately and updates when discovery finishes. A single bare IP is checked for SSH before prompting for a username/password. Comma-separated hostname lists do not ask for a redundant username; bare-IP lists ask once for the shared SSH user, then rely on preflight. Enter never mutates immediately: it opens a scrollable final review of the exact target list, selected steps, persistent file/service effects, prioritised warnings, and rollback command. During apply, an indeterminate spinner, per-step status, current cluster host, and bounded live output replace the raw shell drop; Ctrl+C is explained as stop-after-current-step plus rollback. After curses exits, the completion summary repeats verification, reboot, rollback, firmware, and headless recovery instructions. Colour is used sparingly for hierarchy and state. Small terminals fall back to plain yes/no prompts with the same choices, inline value customisation, and final review.

### Interface walkthroughs

The main GIF above demonstrates the stable guided path: tune clock/memory/display values, explicitly opt in to a high-impact choice, inspect the scrollable exact review, and watch the dry-run progress complete. The additional real-terminal captures below demonstrate the two v0.3 flows users most often need to understand before trusting the tool.

<p align="center">
  <img src="docs/screenshots/tui-experimental.gif" width="76%" alt="experimental optimisation evidence and acknowledgement flow">
</p>
<p align="center">
  <sub><strong>Experimental flow:</strong> all four experiments are visible with evidence labels; selecting one requires a separate acknowledgement and still does not mutate anything until final review.</sub>
</p>

<p align="center">
  <img src="docs/screenshots/tui-cluster.gif" width="76%" alt="multi Spark host entry and exact cluster review flow">
</p>
<p align="center">
  <sub><strong>Multi-Spark flow:</strong> enter several hosts, see the reviewed target count, inspect the frozen host list and exact persistent effects, then choose whether to continue.</sub>
</p>

The command reference remains the complete list of functions; the GIFs intentionally focus on decision points where a wrong click could have operational impact.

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

Password mode requires `sshpass` on the controller only (`sudo apt install sshpass` on Ubuntu). The password is not written to disk, shell history, logs, or the remote copy. Blank password uses keys/agent. Bare-IP detection honours explicit `[host]:port` targets and SSH-config custom ports, warns when SSH is not reachable, and otherwise uses the standard port 22.

For a first-time SSH target, connect once with normal `ssh user@host`, verify the host fingerprint, then rerun sparktuner. The utility deliberately does not silently trust new or changed host keys. For multi-host discovery, only targets already present in SSH config/known_hosts are considered trusted peers.

Remote mode copies `sparktuner` to a temporary file, runs the selected command there with `sudo`, then deletes the copy. In the TUI it uses non-interactive sudo for key auth, or the entered SSH password as the sudo password. If those differ, press `p` in the TUI or pass `--sudo-password` to enter a separate remote sudo password; otherwise run a normal non-TUI apply so sudo can prompt.

### Cross-Spark detection and sync

`sparktuner cluster` inspects the local ConnectX fabric heuristically (standalone/unlinked, likely direct/switchless, likely switched, or unknown) and lists trusted GB10 peers already present in SSH config/known_hosts. It does not scan arbitrary networks and does not accept new host keys automatically during discovery.

The low-friction path is the TUI: press `c` to use discovered trusted peers, or press `i` and enter a comma-separated list such as `spark2,spark3,user@192.168.100.12`. Bare IPs use `--ssh-user` or your current username; in the TUI they prompt once for the shared SSH user. Hostname-only lists skip that redundant prompt. On a GB10 controller, TUI cluster mode includes that machine as the first target so one reviewed selection is applied everywhere in one shot. Every host is probed and green-lit before any mutation.

The equivalent CLI forms are:

```bash
# Discovered trusted peers only; run as the user who owns the SSH keys/agent.
sparktuner apply cpu gpu memory storage --cluster --dry-run --yes
sparktuner apply cpu gpu memory storage --cluster --yes

# Explicit hosts; the local machine first, then both peers.
# This needs root for the local apply while preserving the user's SSH key/agent trust.
sudo -E sparktuner apply cpu gpu memory storage --include-local --hosts spark2,spark3 --yes

# Bare IPs use --ssh-user or the current username.
sparktuner apply cpu gpu memory storage --hosts 192.168.100.11,192.168.100.12 --ssh-user nvidia --yes
```

Hosts are processed one at a time. The first failure stops the sync, attempts interrupted-host rollback, and rolls back already completed peers best-effort. The exact host list shown in review is frozen before mutation. Cluster/multi-host mode uses existing key/agent trust only; use `--host` for password or one-off custom targets. Peer-only runs do not need controller root because the remote payload invokes sudo on each Spark. Noninteractive/TUI runs require passwordless sudo on each target or a verified shared remote sudo password entered with `p`/`--sudo-password`; interactive CLI runs warn when sudo may prompt. `--include-local` does need controller root; if `sudo -E` does not preserve your agent or host trust in your environment, use peer-only mode and apply locally separately.

If peers are reachable only through one bastion Spark, use OpenSSH ProxyJump relay mode:

```bash
sparktuner apply cpu gpu memory storage --hosts spark2,spark3 --ssh-via user@relay-spark --yes
```

The relay is green-lit first, then every target is probed through it. `sparktuner` is still copied only to temporary files on the final targets; the relay does not need the utility installed and does not become an unattended cluster agent. This keeps the trust boundary explicit while giving the one-command operational experience.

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
| `sparktuner status` | Read-only status report, including firmware/fan/CPPC, cgroup device-memory, memory-policy, ConnectX-7 Ethernet, and RoCE MTU diagnostics; add `--host user@spark` for SSH. |
| `sparktuner doctor` | Read-only GPU, firmware, memory, fan, OOM, display-support, network/RDMA, NVIDIA driver-log, CPPC-frequency, cgroup device-memory, core-dump readiness, and detected Basalt/Qwen4 guidance checks. |
| `sparktuner cluster` | Detect local fabric topology and trusted GB10 SSH peers. |
| `sudo sparktuner` / `sudo sparktuner setup` | Open the guided TUI and apply the chosen setup after review. |
| `sudo sparktuner apply cpu gpu` | Apply only selected tweaks. |
| `sudo sparktuner reset cpu` | Restore the recorded original CPU values. |
| `sudo sparktuner clean` | Drop caches and compact memory once. |
| `sudo sparktuner undo` | Best-effort rollback of the setup. |
| `sudo sparktuner firmware` | Refresh and apply LVFS firmware updates after explicit confirmation (or deliberate `--yes`). |

`reset`, `undo`, and `revert` are aliases. Remote rollback is available with `--host`, for example `sparktuner reset cpu --host user@spark`.

Rollback is baseline restoration rather than generation-by-generation undo: reapplying a target does not stack intermediate states, and resetting it restores the earliest recorded pre-sparktuner values. This conservative behaviour is intentional because later overlapping memory/OOM ownership cannot always be attributed safely.

## 🧪 Experimental optimisations

Experimental techniques are **separated from the stable setup** and are always off by default. In the TUI, open them with `X` or the `Experimental…` row; each selection shows its evidence level and risk before it is added, and the final review repeats the warning before anything is applied. Small-terminal fallback mode first asks whether you want to review experiments rather than forcing you through them.

| Experiment | Evidence status | Possible benefit | Important risk |
| --- | --- | --- | --- |
| `thp` | Kernel/community evidence; workload-dependent; not hardware-validated here | May reduce fragmentation and allocation-pressure stalls; the strongest watermark recovery evidence is specific to 64 KiB kernels | Can reduce large-copy bandwidth or regress some AI workloads |
| `oom` | New GB10 userspace mitigation; physically unvalidated in this repository | Pressure-aware reclaim and careful workload termination | May terminate the selected GPU workload |
| `driver` | Community-reported workaround; exact kernel/driver validation required | May avoid specific CUDA weight-loading stalls | Initramfs change and reboot; rollback needs another reboot |
| `cppc` | Hardware-specific workaround; requires DGX OS/kernel validation | May correct CPU frequency-floor behaviour on affected kernels | Initramfs change and reboot; unsupported kernels are skipped |

Runtime-owned experimental lead: **Basalt Qwen4 `prefill_p2`**. The Aktor Lab Qwen4/Basalt recipe reports a strictly opt-in fast-lossy GB10 prefill mode: on one DGX Spark with a 2,200 MHz cap and engine pin `2564611b5f`, cold 5,598-token prompts improved from 3,597.5 to 5,195.0 server tokens/s (+44.4%) and 11,056-token prompts from 4,374.5 to 5,439.5 tokens/s (+24.3%) in the 16K benchmark; default 128K server runs measured +38.3% and +23.1%. The same receipt reports coherent but divergent greedy wording, no `KL = 0` claim, and an intentional refusal when exact-parity mode is requested. This is harness/runtime-specific and changes numerical behaviour, so `sparktuner` does **not** install or enable it. If you already use that recipe and accept the trade-off, benchmark first and manually append `-- --exp prefill_p2=1` to its `tools/start.sh` invocation; `doctor` prints this advisory when it detects a local `Qwen4-Basalt-NVFP4` checkout. Evidence: [fresh-clone prefill_p2 receipt](https://github.com/aktor-lab/Qwen4-Basalt-NVFP4/tree/main/receipts/gb10-basalt-2564611b5f-prefill-p2-20261213) and [experimental feature matrix](https://github.com/aktor-lab/Qwen4-Basalt-NVFP4/blob/main/docs/EXPERIMENTAL_FEATURES.md). Credit: Aktor Lab equal collaborators Lasse (`Maxrio9`) and Niklas Lenz (`Nipale-ai`), building on Jesus Gulfo's `jesdga95/basalt` and Alibaba's Qwen.

These are not part of normal `setup`. Inspect first, then opt in explicitly, for example:

```bash
sudo sparktuner apply thp --dry-run --yes
sudo sparktuner apply thp --yes
sudo sparktuner reset thp
```

Evidence anchors: [Linux THP documentation](https://www.kernel.org/doc/html/latest/admin-guide/mm/transhuge.html), [NVIDIA Grace performance tuning guide](https://docs.nvidia.com/dccpu/grace-perf-tuning-guide/os-settings.html), and a [measured DGX Spark 64 KiB kernel/THP write-up](https://www.junczys.net/blog/recovering-4-1-gib-dgx-spark/). The 64 KiB kernel itself is deliberately not installed by `thp`.

Higher-risk research leads are still **not automated**: alternative 64 KiB kernels, patched `nvidia-uvm` memory savers, display-carveout reclaim, automatic fan control, CPU isolation/IRQ affinity, zswap/page-cluster/swap resizing, cgroup memory-reclaim policy beyond the watchdog, network sysctls/BBR, `kho` boot changes, hardware watchdog policy, and core-dump service changes. They carry boot, firmware, privacy, conflicting-evidence, or workload-specific risks that are not appropriate for a one-click experimental toggle yet.

<a id="tuning-reference"></a>

## 🎛️ Tuning reference

| Tweak | Setup choice | Default | What it does | Customise / restore |
| --- | --- | --- | --- | --- |
| `time` | automatic baseline | chrony, no `rtcsync` | Keeps NTP time but stops the kernel's periodic EFI RTC write associated with the GB10 clock-latch investigation. | `reset time` |
| `storage` | automatic baseline | root disk, 8192 KiB | Raises sequential read-ahead and persists it through udev. | `--disk nvme0n1 --readahead 8192`; `reset storage` |
| `cpu` | asked | `3000` MHz, `schedutil` | Caps only Cortex-X925 P-core policies; E-cores are not capped. | `--cpu 3000`, `--cpu uncapped`; `reset cpu` |
| `gpu` | asked | `2200` MHz | Applies `nvidia-smi -lgc 0,2200` now and at boot. | `--gpu 1800`, `--gpu uncapped`; `reset gpu` |
| `memory` | asked | 512 MiB floor, watermark 100, boost off | Gives kswapd a larger, steadier free-memory reserve for sudden unified-memory GPU allocations and runs a non-lethal pressure/fragmentation watchdog that reclaims file cache, compacts memory, and logs what it would kill. | `--min-free-mb 512 --watermark 100`; `reset memory` |
| `thp` | experimental, off by default | transparent hugepages `never` | May reduce fragmentation/allocation stalls, but can regress bandwidth-sensitive workloads. Applies immediately and persists through tmpfiles. | `sudo sparktuner apply thp`; `reset thp` |
| `oom` | optional, off by default | swap-aware 3 GiB TERM / 1.5 GiB KILL backstop | Enables the watchdog's UMA-aware kill mode and installs earlyoom only as a conventional-memory backstop with workload `--prefer` and critical-service `--avoid` patterns. NetworkManager, systemd-resolved, journald, logind, dbus, and earlyoom receive OOM protection. SSH is deliberately not OOM-protected because child inference processes would inherit that protection. | `sudo sparktuner apply oom`; `--oom-policy ram-only`; `reset oom` |
| `display` | asked | `0.5` GB headless / `auto` desktop | Requests the UEFI display reservation. Headless servers use 0.5 GB by default; desktop/keep-desktop setups use Auto. Applies at next boot. | `--display auto` or `--display 0.5`; `reset display` + reboot |
| `headless` | asked | `multi-user.target` | Boots without starting the desktop; packages remain installed. | `--keep-desktop`; `reset headless` + reboot |
| `services` | asked | `standard` | Disables unused desktop/background services and schedules firmware metadata refresh. | `--services basic\|standard\|extended`; `reset services` |
| `docker` | explicit target | NVIDIA runtime, bounded logs, high nofile, unlimited memlock | Merges missing Docker defaults without overwriting existing daemon settings; restarts Docker when needed. | `sudo sparktuner apply docker`; `reset docker` |
| `wifi` | explicit target | NetworkManager power-save off | Disables Wi-Fi power saving when a NetworkManager Wi-Fi interface is present. | `sudo sparktuner apply wifi`; `reset wifi` |
| `persistence` | explicit target | `nvidia-persistenced` enabled | Reduces repeated GPU initialisation latency at a small idle cost. | `sudo sparktuner apply persistence`; `reset persistence` |
| `kdump` | explicit target | crashkernel/kdump disabled | Reclaims crashkernel memory after reboot, at the cost of kernel crash dumps. | `sudo sparktuner apply kdump`; `reset kdump` + reboot |
| `protect` | explicit target | memory/CPU/IO weighting | Protects the SSH listener, journald, and user slice with weighting only. It deliberately avoids strong SSH OOM-score protection because SSH-launched workloads can inherit it. | `sudo sparktuner apply protect`; `reset protect` |
| `driver` | explicit target | coherent memory mode | Optionally sets NVIDIA `NVreg_CoherentGPUMemoryMode=numa`, or returns to the driver default. Conflicting user modprobe configuration is refused rather than guessed. Reboot/initramfs-dependent and workload-specific. | `sudo sparktuner apply driver --coherent-mode numa`; `reset driver` |
| `cppc` | explicit target | `auto_sel_mode=1` | Enables or persists CPPC auto-selection when the kernel exposes the module parameter. Built-in kernels and conflicting user modprobe configuration are refused rather than guessed. Reboot/initramfs-dependent. | `sudo sparktuner apply cppc`; `reset cppc` |
| `firmware` | manual only | manual | Runs `fwupdmgr refresh` and `fwupdmgr upgrade`. | no rollback |
| `clean` | manual only | manual | Drops caches and compacts memory once before a large load. | no persistent change |

## ↔️ Value presets and safe ranges

TUI ←/→ presets:

| Setting | Presets | Recommended | Stock / maximum |
| --- | --- | --- | --- |
| CPU P-core cap | 2808 / 3000 / 3200 / 3400 / 3900 MHz / Uncapped | 3000 MHz | Uncapped |
| GPU clock cap | 1800 / 2000 / 2200 / 2400 / 2600 / 3003 MHz / Uncapped | 2200 MHz | Uncapped |
| Memory reserve | 256 / 512 / 1024 / 2048 / 4096 MiB | 512 MiB | 4096 MiB expert preset |
| OOM policy | backstop / ram-only | backstop | off unless `oom` is selected |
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
| OOM TERM/KILL floors | 512–32768 MiB / 256 MiB to below TERM |
| Watchdog soft/hard floors | 2–64 GiB / 1 GiB to below soft |
| Firmware refresh time | HH:MM, or `vendor` |
| Display | `auto`, `0.5`, `1`, `2`, or `4` GB |

The highest MHz entries are still caps. `uncapped` is the true stock clock-ceiling removal; firmware, power, and thermal limits still apply.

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
| `storage` | `sudo sparktuner reset storage` | Restores the prior udev rule when one existed, otherwise removes the managed rule, and restores recorded read-ahead. |
| `cpu` | `sudo sparktuner reset cpu` | Restores recorded scaling min/max/governor values. |
| `gpu` | `sudo sparktuner reset gpu` | Restores the recorded locked GPU clock when one existed, otherwise unlocks it, and restores or removes persistent unit files according to the recorded originals. |
| `memory` | `sudo sparktuner reset memory` | Restores or removes the recorded sysctl and watchdog files, then restores recorded values. |
| `thp` | `sudo sparktuner reset thp` | Restores recorded transparent-hugepage modes and removes or restores the tmpfiles rule. |
| `oom` | `sudo sparktuner reset oom` | Restores the prior earlyoom config/service state, watchdog kill-mode drop-in, and OOM-score drop-ins; package remains installed. |
| `display` | `sudo sparktuner reset display` | Requests the recorded display mode; reboot required. |
| `headless` | `sudo sparktuner reset headless` | Restores the prior default boot target; reboot required. |
| `services` | `sudo sparktuner reset services` | Re-enables/starts previously enabled/active services and restores the prior fwupd refresh schedule. |
| `docker` | `sudo sparktuner reset docker` | Restores or removes the recorded `/etc/docker/daemon.json`. |
| `wifi` | `sudo sparktuner reset wifi` | Restores or removes the NetworkManager power-save drop-in. |
| `persistence` | `sudo sparktuner reset persistence` | Restores the recorded `nvidia-persistenced` service state. |
| `kdump` | `sudo sparktuner reset kdump` | Restores GRUB/kdump service state; reboot required. |
| `protect` | `sudo sparktuner reset protect` | Removes managed SSH/journald/user-slice weighting drop-ins; units are not restarted. |
| `driver` | `sudo sparktuner reset driver` | Restores the prior coherent-memory module configuration and regenerates initramfs; reboot required. |
| `cppc` | `sudo sparktuner reset cppc` | Restores the prior CPPC module configuration and regenerates initramfs; reboot required. |

## 🧰 Common customisations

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

# Optional advanced hardening targets; each is reversible but none is in the default setup.
sudo sparktuner apply docker persistence wifi
sudo sparktuner apply kdump     # explicit memory-over-crash-diagnostics choice; reboot required

# Optional memory-pressure guard. The default policy is the safer swap-aware backstop.
sudo sparktuner apply oom
sudo sparktuner apply oom --oom-term-mib 4096 --oom-kill-mib 2048 \
  --memguard-soft-gib 10 --memguard-hard-gib 4

# Expert RAM-only mode for GPU allocations that cannot swap. Read the caveats first.
sudo sparktuner apply oom --oom-policy ram-only \
  --oom-prefer 'vllm|VLLM|llama-server|ollama|tensorfold' \
  --oom-avoid 'systemd|sshd|dockerd|containerd|dbus|NetworkManager|pipewire|wireplumber'

# Inspect readiness without changing anything.
sparktuner doctor

# Optional experimental hardware workarounds; validate on your workload first.
sudo sparktuner apply driver --coherent-mode numa
sudo sparktuner apply cppc
sudo sparktuner apply protect

# Apply the same explicit plan to trusted SSH-discovered Sparks, one at a time.
sudo sparktuner apply cpu gpu memory storage --cluster --dry-run --yes
```

Service modes:

| Mode | Services disabled when installed |
| --- | --- |
| `basic` | Bluetooth, CUPS service/socket/path, cups-browsed, snapd core, and snap repair timer |
| `standard` | `basic` plus DGX Dashboard and dashboard-admin |
| `extended` | `standard` plus avahi, ModemManager, apport, and GNOME remote desktop |

`extended` intentionally avoids boot/storage/logging-critical services such as multipathd and rsyslog.

`fwupd-refresh.timer` is kept enabled so firmware metadata does not become stale. It is already a non-resident systemd timer: it starts a `Type=oneshot` refresh service, which exits after checking. The optimiser schedules that timer daily at 06:00 by default; use `--firmware-refresh-time HH:MM` to choose the local time or `--firmware-refresh-time vendor` to keep the distro schedule.

## 🔁 What needs a reboot?

- `display`: UEFI consumes the request and applies it at the next boot.
- `headless`: takes effect at the next boot.
- `kdump`: crashkernel memory already reserved by the current boot is reclaimed only after reboot.
- `driver` and `cppc`: module-option changes regenerate initramfs and require reboot.
- `protect`: weighting applies when the affected units/slices next start; the utility deliberately does not restart them.
- NetworkManager, systemd-resolved, journald, logind, dbus, and earlyoom OOM protection: takes effect when those services restart or at the next boot.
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

`sudo sparktuner firmware` covers only the two `fwupdmgr` commands and now requires interactive confirmation or deliberate `--yes`. Firmware is never part of `setup`, because OEM GB10 systems may use different channels and firmware rollback is outside this tool's scope.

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

- Noninteractive `setup` is server-oriented and includes `headless` plus service disabling. Guided TUI/fallback mode leaves both off until explicitly enabled. Use `--keep-desktop` or `--skip` if that is not what you want.
- The 2200 MHz GPU default is the recommended balance of throughput, power, and heat. Choose 1800–2000 MHz for maximum efficiency when some prefill slowdown is acceptable, or higher/`uncapped` when compute throughput matters most.
- The 3000 MHz CPU default is the community P-core efficiency point. E-cores are deliberately not capped.
- The memory watchdog is intentionally non-lethal unless `oom` is explicitly applied. In dry-run mode it logs the victim it would choose. In kill mode it uses MemAvailable, the GB10-conservative KReclaimable adjustment, MemFree, PSI, allocation-rate projection, and swap-drain rate before acting; it first asks the kernel to reclaim file cache, then uses NVML per-process GPU memory where available with protected-process exclusions, SIGTERM before SIGKILL, cooldowns, and kill-rate limits.
- The watchdog compacts only when order-10 free blocks are scarce, more than 12 GiB is conservatively available, and at least five minutes have passed since the previous compaction. Compaction can still briefly stall the machine. earlyoom remains useful only as a backstop: its kernel `oom_score` victim selection can still be wrong for NVIDIA UMA allocations, especially in expert RAM-only mode.
- Docker hardening can restart Docker and interrupt running containers. Existing `/etc/docker/daemon.json` values win over the packaged defaults.
- `kdump` trades kernel crash diagnostics for memory headroom. It is explicit-only and never part of `setup`.
- Network status diagnoses ConnectX-7 Ethernet MTU/link state and exposed RoCE MTU; it never changes MTU, netplan, subnets, routes, or kernel boot parameters. Community multi-node evidence around `kho=off`, kernel 7.0.0-1019, and later kernel/driver combinations is conflicting, so `doctor` surfaces the caveat only as validation guidance.
- Larger read-ahead helps sequential eager/no-mmap model loads. It does not fix mmap page-fault overhead.
- Do not purge the desktop as a substitute for headless boot; package dependency cascades can remove Spark platform packages.
- Firmware/OTA updates can re-enable disabled services; run `sparktuner status` after major updates.
- If a machine is already in the GB10 low-clock/EC latched state, the chrony tweak does not clear it. Shut down, remove AC power for one to five minutes, boot, then apply `time`.

## 🙏 Optimisation credits

This utility packages community research; it does not claim those discoveries as its own. X handles are linked only when confirmed. Where no individual is publicly known, the source project or documentation is credited instead.

| Optimisation | Credit | Primary sources |
| --- | --- | --- |
| Stuck clock fix: chrony without `rtcsync` | Christopher Owen ([@christopherowen](https://x.com/christopherowen)) | [EC-mailbox root-cause post](https://forums.developer.nvidia.com/t/stuck-gpu-clock-on-gb10-500-850-mhz-traced-to-a-clock-write-in-the-ec-mailbox-workaround-and-firmware-request/391208) · [spark-ds41f time-sync PR](https://github.com/christopherowen/spark-ds41f/pull/1364) |
| GPU clock cap | Aleksandar Grbic | [gb10-clock-cap](https://github.com/agjs/gb10-clock-cap) |
| CPU P-core cap | trevtravtrev† · jetspark | [trevtravtrev/sparktuner](https://github.com/trevtravtrev/sparktuner) · [Let's optimize DGX Spark](https://forums.developer.nvidia.com/t/lets-optimize-dgx-spark/387929) |
| Unified-memory watermarks | Adithya Rajendran · al-engr production operators | [gb10-hardening](https://github.com/Adithya-Rajendran/gb10-hardening) · [memory-pressure analysis](https://adithya-rajendran.com/blog/dgx-spark-unified-memory-oom-hardening) · [DGX Spark — How We Run Them](https://al-engr.com/dgx-spark-how-we-run-them.html) |
| earlyoom backstop tuning | Adithya Rajendran · Shahizat | [gb10-hardening](https://github.com/Adithya-Rajendran/gb10-hardening) · [Mitigating OOM freezes](https://forums.developer.nvidia.com/t/mitigating-oom-system-freezes-on-uma-based-single-board-computers/362769) |
| GB10 pressure detection and NVML victim attribution design | X1X1010 memguard | [memguard](https://github.com/X1X1010/memguard) |
| Critical-service OOM protection | Geeta Chauhan | [Hardening Your DGX Spark for AI Workloads](https://geetachauhan.substack.com/p/hardening-your-dgx-spark-for-ai-workloads) |
| Diagnostics, firmware/fan guards, CPPC/coherent-memory research | malvavisc0 ([@minimalvavisco](https://x.com/minimalvavisco)) | [PR #25 research and implementation](https://github.com/0xWhiteMage/DGX-Spark-GB10-SystemOptimiser/pull/25) |
| Cross-Spark detection/sync idea | javierbits | [issue #26](https://github.com/0xWhiteMage/DGX-Spark-GB10-SystemOptimiser/issues/26) |
| Fragmentation compaction watchdog | MiaAI Lab community incident analysis | [DeepSeek multi-node fragmentation issue](https://github.com/MiaAI-Lab/DeepSeek-v4.1-Flash-DGX-Sparks/issues/23) |
| Docker runtime, log, and ulimit hardening | eous · Techno Tim ([@TechnoTimLive](https://x.com/TechnoTimLive)) | [dgx-spark-tune](https://github.com/eous/dgx-spark-tune) · [Ubuntu Server on DGX Spark](https://technotim.com/posts/ubuntu-gb10/) |
| Wi-Fi power-save disable and NVIDIA persistence mode | eous | [dgx-spark-tune](https://github.com/eous/dgx-spark-tune) |
| kdump/crashkernel memory reclaim option | Marcin Junczys-Dowmunt | [Recovering 4.1 GiB of RAM on NVIDIA DGX Spark](https://www.junczys.net/blog/recovering-4-1-gib-dgx-spark/) |
| ConnectX-7 network diagnostics | sparkrun · kernelsparks · Kdurazzo | [sparkrun networking guide](https://sparkrun.dev/getting-started/networking/) · [cluster ports, cables, and topologies](https://kernelsparks.com/posts/dgx-spark-cluster-ports-cables-topologies/) · [dual-Spark cluster guide](https://github.com/Kdurazzo/dual-dgx-spark-config-guide) |
| Unified-memory cgroup/device-memory evidence and forensic diagnostics | lcasarin-maker/blackbox · ktaolab/gpu-oom-guard · Alan Turing Institute preflight | [blackbox](https://github.com/lcasarin-maker/blackbox) · [gpu-oom-guard](https://github.com/ktaolab/gpu-oom-guard) · [preflight](https://github.com/alan-turing-institute/preflight) |
| ConnectX/RoCE MTU, `kho`, and 64 KiB-kernel caveats | Christopher Owen · kindlingai | [dgx-spark-networking](https://github.com/christopherowen/dgx-spark-networking) · [kindling-spark-os](https://github.com/kindlingai/kindling-spark-os) |
| Swap/zswap/page-cluster/memory-reclaim research lead | Chiron Courseworks | [DGX-Spark-Swap-Tuning](https://github.com/Chiron-Courseworks/DGX-Spark-Swap-Tuning) |
| Display memory reservation | NVIDIA documentation · al-engr production operators | [DGX Spark UEFI settings](https://docs.nvidia.com/dgx/dgx-spark/uefi-settings.html) · [DGX Spark — How We Run Them](https://al-engr.com/dgx-spark-how-we-run-them.html) |
| NVMe read-ahead 8192 | sumitg, NVIDIA forum | [Slow mmap/model-loading thread, post 11](https://forums.developer.nvidia.com/t/very-slow-mmap-on-dgx-spark-that-affects-model-loading-questions-to-nvidia/349886/11) |
| Headless boot and idle-service reduction | jetspark · Techno Tim ([@TechnoTimLive](https://x.com/TechnoTimLive)) · Sggin1 | [Let's optimize DGX Spark](https://forums.developer.nvidia.com/t/lets-optimize-dgx-spark/387929) · [Ubuntu Server on DGX Spark](https://technotim.com/posts/ubuntu-gb10/) · [Memory creep on DGX Spark](https://forums.developer.nvidia.com/t/memory-creep-on-dgx-spark-where-your-128-gb-actually-goes-and-how-to-stop-it/364886) |
| Clean memory: cache drop and compaction | Christopher Owen ([@christopherowen](https://x.com/christopherowen)) | [spark-ds41f](https://github.com/christopherowen/spark-ds41f) |
| Firmware metadata refresh scheduling | Peter Morris ([@MrPeterLMorris](https://x.com/MrPeterLMorris)) | Community scheduling feedback |
| Firmware update path | NVIDIA | [OS and Component Update Guide](https://docs.nvidia.com/dgx/dgx-spark/os-and-component-update.html) · [DGX Spark release notes](https://docs.nvidia.com/dgx/dgx-spark/release-notes.html) |

† The `trevtravtrev` X account appears likely to belong to the sparktuner author, but that attribution is not confirmed, so only the GitHub source is linked.

<a id="release-notes"></a>

## 📝 Release notes

| Release | Status | Notes |
| --- | --- | --- |
| v0.3 | Release candidate | Consolidates the v0.3 milestone: adaptive preflight detection, UMA-aware memory guarding, cross-Spark sync, exact review/apply flow, machine-safety hardening, `doctor`, hardware guards, opt-in driver/CPPC/protect targets, polished guided interface, and explicit recommended-value markers. See [CHANGELOG.md](CHANGELOG.md#03---unreleased). |
| v0.3.0–v0.3.3 | Deleted preview artifacts | Short-lived public pre-release/scan artifacts deleted on 2026-12-14 after maintainer review. They are consolidated into the v0.3 release candidate and must not be used or recreated as a patch series. |
| v0.2 | Current `main` | Guided TUI, reversible tuning, SSH targets, update checks, rollback hardening, firmware scheduling, and polished documentation. See [CHANGELOG.md](CHANGELOG.md#020---2026-12-10). |
| v0.1 | Initial release | Dependency-free CLI baseline for clock, memory, display, storage, service, and firmware tuning. See [CHANGELOG.md](CHANGELOG.md#010---2026-12-09). |

The changelog follows the [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) structure. v0.3 remains a branch-based release candidate so users can inspect and pin exact revisions without noise from unmerged patch tags; promotion to `main` and a single annotated `v0.3.0` release tag remain separate maintainer decisions after physical GB10 and multi-Spark validation.

## 🧪 Development

```bash
python3 -m py_compile sparktuner
python3 -m unittest discover -s tests -v
./sparktuner setup --dry-run --yes --allow-non-gb10
```

Evidence, measurements, exclusions, and source links: [docs/research.md](docs/research.md). Contribution and review expectations: [CONTRIBUTING.md](CONTRIBUTING.md).

### Branch, PR, and release hygiene

- `main` is the published stable line; `v0.3` is the integration branch for the current v0.3 release candidate.
- Each focused change should land through its own reviewable PR into `v0.3`; large cross-cutting work should be split by semantic layer rather than pushed directly.
- Release-candidate builds report `v0.3`; no v0.3.x patch release tags are cut while the milestone is unmerged.
- When the milestone is accepted, open one release PR from `v0.3` into `main`, merge only after validation and review, then create the single annotated `v0.3.0` release tag and assets from the merged commit.
- The deleted v0.3.0–v0.3.3 public pre-releases were preview/scan artifacts, not an ongoing patch series; do not recreate them before the merged release.

---

<div align="center">
<strong>DGX Spark / GB10 System Optimiser</strong> · <a href="https://x.com/0xWhiteMage">@0xWhiteMage</a> · <a href="https://kearugalabs.com">KearugaLabs</a> · <a href="mailto:mage@kearugalabs.com">mage@kearugalabs.com</a><br>
Community tooling, not an NVIDIA-supported product.
</div>
