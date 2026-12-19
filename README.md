<div align="center">
  <h1>⚡ Local AI System Optimiser</h1>
  <p>
    <strong>by thewhitemage.</strong> · <strong>v0.4</strong><br>
    <strong>Your hardware is faster than its defaults.</strong><br>
    One guided command finds what your DGX Spark, RTX box, Apple Silicon Mac, or AMD/Linux machine is leaving on the table for local AI — detects exactly what you run, applies only what is proven safe for it, measures the difference, and lets you undo every single change.
  </p>
  <p>
    <a href="https://github.com/0xWhiteMage/DGX-Spark-GB10-SystemOptimiser/actions/workflows/test.yml"><img src="https://github.com/0xWhiteMage/DGX-Spark-GB10-SystemOptimiser/actions/workflows/test.yml/badge.svg" alt="CI"></a>
    <a href="https://github.com/0xWhiteMage/DGX-Spark-GB10-SystemOptimiser/tree/repobeagle"><img src="https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/0xWhiteMage/DGX-Spark-GB10-SystemOptimiser/repobeagle/badge.json" alt="RepoBeagle security scan"></a>
    <a href="README.md"><img src="https://img.shields.io/badge/version-v0.4-111111?style=for-the-badge" alt="Version"></a>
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
    <a href="#whats-new-v04">New in v0.4</a> ·
    <a href="#quick-start">Quick start</a> ·
    <a href="#safety-first">Safety</a> ·
    <a href="#guided-tui">TUI</a> ·
    <a href="#linux-and-ssh-targets">SSH</a> ·
    <a href="#verify-with-an-agent-first">Agent audit</a> ·
    <a href="#benchmark-evidence">Benchmarks</a> ·
    <a href="#tuning-reference">Reference</a> ·
    <a href="#restore-or-uncap">Restore</a> ·
    <a href="#release-notes">Release notes</a>
  </p>
</div>

---

<p align="center">
  <img src="docs/screenshots/tui-usage.gif" width="88%" alt="TUI optimisation demo">
</p>
<p align="center">
  <sub>Watch it work: the optimiser detects your hardware, shows only what is relevant to it, explains every trade-off before anything changes — and everything reversible stays reversible.</sub>
</p>
<details>
<summary>View the compact 80×24 layout</summary>
<p align="center">
  <img src="docs/screenshots/tui-compact.png" width="82%" alt="compact guided TUI layout">
</p>
</details>

<a id="what-you-get"></a>

## ✨ What you get

| Hook | What you actually get |
| --- | --- |
| 🚀 **Bigger models on the same machine** | Raise the memory-map and Apple GPU memory ceilings that quietly decide what fits — vLLM-class serving hits the old defaults long before your RAM runs out. |
| ⚡ **Throughput your OS was hiding** | Independent measurement shows power mode alone swings 1.4–3.8× tokens/s on Apple Silicon; the optimiser detects and surfaces exactly these levers. |
| 🧠 **+2 GiB memory headroom, measured** | A production eight-Spark baseline measured about +2.0 GiB versus the stock desktop setup — more room for weights and KV cache. |
| 🌡️ **Cooler and quieter at the same speed** | Clock caps tuned where thermal throttling was wasting power anyway; never a claim that one wattage fits every card. |
| 🎯 **Only what fits your exact machine** | The optimiser detects your hardware first and shows only the settings relevant to it — nothing sprayed generically, nothing misapplied. |
| 🛟 **Undo anything, anytime** | Dry-run preview first, exact before-values recorded per change, best-effort `reset` for everything reversible. |
| 📈 **Proof, not vibes** | Optional per-target before/after measurements — memory bandwidth, telemetry, even your own tokens/s command — saved for review in `doctor`. |
| 🌐 **Your whole fleet from one terminal** | Target machines over SSH or roll out to a cluster; each host adapts to its own detected hardware. |

Evidence, measurements, exclusions, and source links live in [docs/research.md](docs/research.md) and the [v0.4 evidence matrix](docs/v0.4-local-ai-evidence.md).

<a id="whats-new-v04"></a>

## 📏 Prove it on your own machine

**No vibes — every change is measured before and after, on your hardware, with your own inference workload.** Give the optimiser one benchmark command and it becomes a testing harness: each optimisation is applied, measured, and the delta is recorded — tokens per second, memory bandwidth, and minimum free memory — so you can see exactly which tweaks earned their place and roll back the ones that did not.

- 🔬 **Per-change evidence** — apply measures before/after every target and stores the deltas; `doctor` shows them in plain numbers
- ⚖️ **Honest by design** — it warns that sequential measurements are noisy rather than overselling causation
- 🧰 **Engine-agnostic** — works with llama.cpp, Ollama, vLLM, MLX, or anything that prints tokens/s; the optimiser never touches your engine, only the OS and hardware underneath it
<p align="center">
  <img src="docs/screenshots/bench-process.gif" alt="Guided benchmark process: detect the harness, review the command, watch each change measured live" width="720"><br>
  <sub>The full loop: detect what is running, pick the harness and model, review the exact command, then watch every change measured live — kept or reverted in plain numbers.</sub>
</p>

- 🧭 **Detects your harness for you** — press `B` in the guided interface and it detects inference engines **serving right now** (Ollama, llama.cpp server, LM Studio, vLLM on their default ports) and measures through the engine's own API when it reports server-side tokens/s, plus installed Ollama, llama.cpp, vLLM, MLX, LM Studio, and exo harnesses — constructs the command for you to review and edit, and measures through your real workload. `--benchmark-harness auto` does the same non-interactively
- 🔄 **Automatic rollback of unproven changes** — pass `--rollback-unproven PCT` and any target whose tokens/s regresses beyond your threshold is reverted on the spot, before the next one applies: the optimiser keeps only what earned its place
- 🙋 **Community-driven promotion** — experimental tweaks graduate to recommended only when real hardware measurements prove them (see *Validate on your hardware* below)

## 🆕 What is new in v0.4

<details>
<summary><strong>📦 Everything that changed in v0.4 — full notes</strong></summary>

> **Status:** v0.4.0 is the stable release on `main`; it generalises the v0.3 GB10 work across local-AI hardware. The full, versioned notes are in [CHANGELOG.md](CHANGELOG.md).

| Area | What changes in v0.4 | Why it helps |
| --- | --- | --- |
| 🧭 Generic local-AI positioning | The project becomes **Local AI System Optimiser**, with `systemoptimiser` as the primary installed command and `aituner`/`sparktuner` retained as compatibility aliases. | The utility is no longer conceptually limited to DGX Spark while remaining backwards-compatible for existing users. |
| 📈 Benchmark evidence | New `bench` workflow combines a lightweight memory-copy test, thermal/power/utilisation/memory telemetry, and an optional user-supplied inference command; `apply --benchmark` records per-target before/after evidence for `doctor`. | Users can see whether a change earned its place instead of trusting universal tuning claims, without the optimiser choosing a model runtime for them. |
| 🔍 NVIDIA hardware inventory | `status`, `doctor`, and preflight report GPU name, RTX/GB10 family, compute capability, driver/CUDA capability, VRAM use, power constraints, clocks, memory clocks/temperature, kernel PCI Resizable BAR state, driver/kernel-module consistency, and PCIe generation/width where exposed. | Recommendations are based on the installed GPU instead of a one-size-fits-all preset. |
| 🎮 RTX 20/30/40/50 awareness | Turing, Ampere, Ada, and consumer Blackwell receive datatype-capability guidance: FP16/INT8 on Turing, BF16 plus runtime-dependent W8A8 INT8 prefill paths on Ampere, FP8 software dependencies on Ada/Blackwell, and R570+/CUDA 12.8 Blackwell baselines and CUDA 12.9+ caveats for FP8 block scaling. | Users see which AI runtime paths are plausible without the tool pretending model-format choice is a system tweak. |
| ⚡ PCIe power experiments | New explicit `power` target validates user-selected watts or percentage against each GPU's reported VBIOS power range and refuses cards that do not report that range, applies per-GPU limits, persists them through systemd using stable GPU UUID/PCI selectors where available, and restores first-observed limits on rollback. | Performance-per-watt, thermal, acoustic, and sustained-throughput experiments become reversible without hard-coding a universal wattage. |
| ⏱️ Multi-GPU clock control | Experimental PCIe graphics clock ceilings can target all GPUs or selected `--gpu-index` values and persists boot-time ceilings using stable GPU UUID/PCI selectors where available, and restores per-GPU locked clocks where the driver exposes them; otherwise undo resets clocks to the driver default. | Benchmark consistency and efficiency tests work on multi-GPU workstations rather than assuming one GB10 GPU. |
| 🧷 RTX-safe default setup | PCIe NVIDIA systems use `storage`, `persistence`, `headless`, and `services`; GB10-only UMA memory, display, CPPC, coherent-driver, and timing tweaks are refused rather than misapplied. | Generic does not mean careless: platform-specific mutation stays platform-specific. |
| 🩺 PCIe AI doctor | Read-only guidance covers persistence, evidence-labelled power/clock experiments, PCIe link degradation, datatype capability, memory temperature/clock behaviour, NUMA placement, batching, KV-cache/flash-attention, speculative-decoding, multi-GPU topology/split mode, memory-clock/P-state diagnosis, kernel-stability warnings, and MoE offload considerations, plus techniques deliberately not automated. | Users get practical next steps without unsafe firmware, driver, vBIOS, or kernel-module mutation. |
| 🧪 Experimental UX retained | v0.3's separate default-off experimental menu, evidence/risk acknowledgement, final-review warnings, and rollback-first design remain intact. | Newer techniques are easy to try without being mistaken for stable defaults. |
| 🍎 Apple Silicon support | macOS is detected as a unified-memory platform. Optional `macheadless` configures vendor `pmset` sleep/network-wake/power-return behaviour where the Mac reports support; the recommended opt-in `macgpu` can raise the Apple GPU wired-memory ceiling with boot persistence, while experimental `macpower` can set High/Low/Automatic charger power mode with rollback. | Larger models can remain GPU-resident and supported Macs can avoid severe Low Power throughput losses without pretending those controls are stable universal defaults. |
| 🐧 Generic Linux, AMD Radeon/Ryzen, and Omarchy awareness | Unknown non-NVIDIA Linux no longer receives GB10 defaults. `doctor` reports distribution, CPU/platform power profile, AMD DRM/ROCm inventory, VRAM/GTT, power cap, temperature, PCIe link, and Omarchy ownership; explicit experimental `amdpower`, `amdpowercap`, and `amdmem` support affected AMD systems. | Users get useful measurement guidance and safe reversible controls without copying GB10/NVIDIA mutations onto the wrong machine. |

<a id="rtx-support"></a>

</details>

## 🎮 RTX series support matrix

<details>
<summary><strong>🎮 RTX 20/30/40/50 support matrix — per-generation datatype and driver detail</strong></summary>

The optimiser does **not** invent per-series magic settings. The evidence shows that model datatype, batching, engine choice, cooling, board power limits, and workload phase usually matter more than universal operating-system presets. v0.4 therefore detects capability, applies only reversible system actions, and gives advice where the decision belongs to the application.

New addons follow a strict evidence gate: normal recommendations require vendor documentation or reproducible multi-system evidence plus bounded downside and rollback. Mutating ideas supported only by one machine, one engine/version, forum anecdotes, or unvalidated measurements stay in the explicit experimental section; runtime-owned decisions remain advisory. Read-only detection can be added earlier because it does not mutate the machine.

| Family | Detection | AI capability guidance | System actions in v0.4 |
| --- | --- | --- | --- |
| RTX 20 / Turing | Compute capability 7.5 or RTX 20xx name | Prefer FP16/INT8 paths; BF16 is unavailable. | Inventory, persistence, storage, headless/services, explicit clock/power experiments, PCIe diagnostics. |
| RTX 30 / Ampere | Compute capability 8.6 or RTX 30xx name | BF16 is available; FP8 is not a Transformer Engine datatype on CC 8.6. | Same cross-series actions; power measurements are explicitly treated as conflicting and board-specific. |
| RTX 40 / Ada | Compute capability 8.9 or RTX 40xx name | Per-tensor FP8 depends on a sufficiently new CUDA/cuBLASLt/runtime stack. | Same cross-series actions plus software-capability guidance. |
| RTX 50 / consumer Blackwell | Compute capability 12.0 or RTX 50xx name | FP8 block scaling needs CUDA 12.9+; NVFP4 support is partial on consumer 12.x GPUs. | Same cross-series actions with stronger driver/CUDA currency warnings. |
| GB10 / DGX Spark | Compute capability 12.1, GB10/DGX Spark/Ascent GX10 platform identity | Unified-memory behaviour requires the separate GB10 memory/display/thermal model. | Full v0.3 GB10 optimisation set, memory guard, display reservation, firmware/fan guards, and cross-Spark sync. |

The detailed evidence labels, measurements, conflicting results, and excluded techniques are in [docs/v0.4-local-ai-evidence.md](docs/v0.4-local-ai-evidence.md).

<a id="mac-linux-support"></a>

</details>

## 🍎 Apple Silicon, AMD/Intel graphics, and generic Linux

<details>
<summary><strong>🍎 Apple Silicon, AMD/Intel, generic Linux — platform-by-platform detail</strong></summary>

| Platform | What v0.4 detects | What it can change | Evidence posture |
| --- | --- | --- | --- |
| Apple Silicon macOS | macOS version, ARM64 model/CPU, unified-memory size, `iogpu.wired_limit_mb`, charger power mode, `pmset` sleep/network-wake/power-return capabilities and values, Low Power Mode, and swap pressure | Optional capability-gated `macheadless`; recommended opt-in `macgpu`; explicit experimental `macpower`; no invisible stable baseline | Apple documents Energy settings, power-return behaviour, High Power Mode, and `pmset`; Apple's MLX documentation documents the wired-limit sysctl. |
| AMD Radeon/Ryzen Linux | AMD DRM devices, driver-positive APU `vddnb` topology where exposed, PCI identity including unbound AMD display devices, VRAM/GTT use, `power_dpm_force_performance_level`, `power1_cap` limits/default, power/temperature, PCIe link, ROCm tools, RDNA3.5 kernel compatibility, IOMMU/PerfOpt state, deprecated `gttsize`, TTM `pages_limit`, and TTM `page_pool_size` | Explicit experimental `amdpower`, `amdpowercap`, and `amdmem`; no automatic power, clock, voltage, fan, runtime, or driver mutation | Kernel/AMD documentation plus reproducible RDNA3/RDNA3.5 measurements; power, thermal, memory-pressure, mixed-GPU, and hardware-specific risks are explicit. |
| Intel graphics Linux | Intel PCI display devices, xe/i915 driver binding, PCIe link, kernel PCI Resizable BAR exposure, and xe hwmon power limits where present | Read-only diagnostics plus explicit experimental `intelpowercap` when xe exposes `power1_max`/`power1_rated_max`; no boot flags, firmware changes, force-probe flags, fan control, or runtime selection | Intel documents topology/power/kernel checklist items and xe hwmon interfaces. xe-versus-i915 measurements are promising but version/stability-dependent, so force-probe boot flags remain non-automated. |
| Generic Linux | Distribution, CPU governor/energy preference, power-profiles-daemon, ACPI platform profile, block-device read-ahead, memory pressure | Stable `storage`; explicit experimental `linuxpower` where power-profiles-daemon is available; experimental `thp` where appropriate; no GB10/NVIDIA mutation | Safe baseline only. Platform-specific controls are refused when the hardware is absent. |
| Omarchy/Arch | Omarchy command presence plus power-profiles-daemon state | No power-profile takeover; `linuxpower` is refused and `doctor` advises native `omarchy powerprofiles set ac performance` | Omarchy owns per-source power-profile state. The optimiser must not fight that user/desktop policy. |

Apple examples:

```bash
# Inspect first; nothing is written.
sudo systemoptimiser apply macheadless macgpu macpower --dry-run --yes

# Configure only the vendor-supported always-on behaviour.
sudo systemoptimiser apply macheadless --yes

# Separately test the experimental performance/memory settings.
sudo systemoptimiser apply macgpu macpower --yes

# Restore the recorded headless power values, wired limit, and charger power mode.
sudo systemoptimiser reset macheadless macgpu macpower
```

`macheadless` is the Mac Studio/Mac mini-style always-on option. macOS has no separate supported “headless version” or supported way to remove its graphical stack, but a Mac can run without a display; the target uses only vendor `pmset` controls: charger system sleep `0`, network wake when the Mac reports `womp`, and power-return when the Mac reports `autorestart`, or always-on-power-connect behaviour when it reports newer `autorestartatconnect`. Capability detection uses `pmset -g cap` rather than hard-coded model identifiers; because that capability list describes the current power source, a battery-powered portable Mac must be connected to its charger before charger-only support is treated as verified. Apple's newer “start up when power is connected: Always” behaviour is limited to Mac mini or iMac models introduced in 2024 or later and Mac Studio models introduced in 2025 or later on macOS 26.5 or later. Battery policy is unchanged, rollback restores the recorded values, and SSH/Remote Login plus FileVault/login unlock remain separate user-owned security decisions.

`macgpu` accepts MiB, a percentage such as `--mac-gpu-limit 80%`, or `default`. It must leave at least 2 GiB for macOS/applications, warns below 4 GiB, and now also warns below the independent-guidance 8–16 GiB headroom band. `doctor` explains that it is a capacity unlock rather than a speed tweak and reports Low Power Mode plus active swap use. The ceiling is re-applied at boot through a managed RunAtLoad LaunchDaemon until reset. `macpower` changes only the charger power mode (`automatic`, `low`, or `high`); battery policy is unchanged, and unsupported Macs are refused when the power mode cannot be read or when `pmset -g cap` omits the requested Low/High Power capability. On a portable Mac, connect the charger before applying Low or High so the capability probe describes charger power rather than battery power.

AMD/Linux examples:

```bash
# Read distribution, power-profile, Omarchy, ROCm, and AMD GPU/memory state.
systemoptimiser doctor

# Test the measured Strix Point-style fabric-clock workaround on an affected AMD system.
sudo systemoptimiser apply amdpower --amd-power high --dry-run --yes
sudo systemoptimiser apply amdpower --amd-power high --yes
sudo systemoptimiser reset amdpower
```

`amdpower` writes only the AMD sysfs performance level, records the original value, supports the same `--amd-device card0,card1` selection as `amdpowercap`, and normally resets at reboot. It can substantially increase power, heat, fan noise, and battery drain; benchmark tokens/sec, temperature, power, and memory-bandwidth behaviour before keeping it.

Broader AMD RDNA/RDNA3.5 experiments are explicit and reversible:

```bash
# Inspect the power cap first; percentages are of the factory default cap.
sudo systemoptimiser apply amdpowercap --amd-power-cap 90% --dry-run --yes
sudo systemoptimiser apply amdpowercap --amd-power-cap 272 --yes
sudo systemoptimiser reset amdpowercap

# On unified-memory Ryzen/RDNA3.5 systems, inspect the boot-time TTM/GTT plan.
sudo systemoptimiser apply amdmem --amd-memory-limit 65% --dry-run --yes
sudo systemoptimiser apply amdmem --amd-memory-limit 96 --yes
sudo systemoptimiser reset amdmem
```

`amdpowercap` writes `power1_cap` within the driver/vBIOS-reported range, refuses cards that do not expose the factory-default and current cap needed for safety/rollback, refuses to raise a card above its factory default, accepts watts, percent, `minimum`, or `default`, and can target cards with `--amd-device card0,card1`. `minimum` means the positive driver-reported `power1_cap_min`, never a guessed hard-coded wattage. It is immediate and normally resets at reboot. The 90% starting point is only an experiment: one RX 7900 XTX measurement log found about 2.2% less decode throughput for 9.9% less board power at 272 W versus 303 W, but another card, cooler, model, engine, or prompt/decode mix can behave differently.

`amdmem` is for unified-memory Ryzen/RDNA3.5 systems. It writes a managed `/etc/modprobe.d/ttm.conf` TTM `pages_limit`, regenerates initramfs only when TTM is detected inside the current image (or conservatively when that cannot be determined), and requires reboot. AMD documents this shared GTT/TTM approach as preferable to large permanent firmware carve-outs, but it raises memory-pressure risk. The parser refuses values above 90% of RAM or values leaving under 4 GiB for Linux/applications, warns under 8 GiB, refuses to overwrite a user-owned TTM configuration, and refuses mixed discrete/integrated or unreported AMD display topologies because TTM `pages_limit` is global. Omarchy issue #21730 measured a 25–30% multi-GPU ROCm slowdown after an erroneous global raise on a discrete-card workstation.

On non-Omarchy Linux with power-profiles-daemon, `linuxpower` is an explicit experiment:

```bash
sudo systemoptimiser apply linuxpower --linux-power performance --dry-run --yes
sudo systemoptimiser apply linuxpower --linux-power performance --yes
sudo systemoptimiser reset linuxpower
```

It changes the current daemon profile and records the original profile for rollback, but the desktop/OS may later retake power policy. It is refused when an active TuneD, auto-cpufreq, or TLP service already owns power policy. On Omarchy it is deliberately refused; use `omarchy powerprofiles set ac performance` so Omarchy remembers the per-source choice correctly.

`doctor` now adds the evidence-safe diagnostics that are useful before any mutation: kernel PCI Resizable BAR exposure, NVIDIA kernel-module/userspace version mismatches, Intel xe/i915 topology and power-limit exposure, swappiness/swap/zswap/zram memory policy, multi-node GPU NUMA topology, AMD `vddnb`/hidden-discrete topology safeguards, active power-policy daemon conflicts, AMD RDNA3.5 kernel-support checks, Linux 7.4 PerfOpt expectations, unsafe `amd_iommu=off`/explicit PerfOpt-disable warnings, deprecated `amdgpu.gttsize`, permanently reserved `ttm.page_pool_size`, TTM ceiling as a percentage of RAM, NVIDIA power draw versus configured cap, zero-fan/high-power suspicion, Apple Low Power Mode/swap pressure, cgroup `dmem` device-memory registration, Linux core-dump readiness, and GB10 CPPC feedback-counter delivered-frequency samples. These are read-only detections, not proof that a tuning change will help.

<a id="quick-start"></a>

</details>

## 🚀 Quick start

> **Target machine:** Linux with a supported NVIDIA GB10/DGX Spark or RTX GPU, generic Linux for safe baseline/storage guidance, AMD Radeon/Ryzen Linux for explicit `amdpower`/`amdpowercap`/`amdmem`, or Apple Silicon macOS for optional `macheadless` and explicit `macgpu`/`macpower`. Windows and Intel Macs are not tuning targets.

```bash
git clone https://github.com/0xWhiteMage/DGX-Spark-GB10-SystemOptimiser.git
cd DGX-Spark-GB10-SystemOptimiser

# 1. Inspect the exact plan first. Nothing is written.
./systemoptimiser setup --dry-run --yes

# 2. Install and open the guided optimiser.
sudo ./install.sh
sudo systemoptimiser setup
# Bare `sudo systemoptimiser` opens the same guided setup.
```

Prefer automation? The recommended plan is server-oriented: it may enable headless boot, reduce desktop/background services, and disable the DGX Dashboard update path on GB10 unless you opt out. Read the dry-run output first, especially on a workstation.

```bash
sudo systemoptimiser setup --yes                              # accept recommendations after reviewing them
sudo systemoptimiser setup --yes --skip headless,services     # customise noninteractively
```

`systemoptimiser` is the primary installed command. `aituner`, `sparktuner`, `sparktweak`, and `dgxgb10tweak` remain compatibility aliases.

Stable interactive builds open with a brief branded update check against the GitHub `main` commit. If the installed build differs, they ask before downloading the exact approved commit, syntax-checking it, and installing it transactionally. Update payloads are not cryptographically signed yet because no maintainer release-signing key exists; use a manual verified checkout if you require that stronger supply-chain guarantee. Development builds whose version contains `dev` skip that check because they intentionally differ from stable `main`. Noninteractive `--yes` and dry runs skip it; use `--no-update-check` or `SYSTEMOPTIMISER_NO_UPDATE_CHECK=1` to opt out; legacy `SPARKTUNER_NO_UPDATE_CHECK=1` is also honoured.

<a id="safety-first"></a>

## 🛡️ Safety first

<details>
<summary><strong>🛡️ Safety guarantees, rollback model, and what is never touched</strong></summary>

This utility is designed to tune, not damage. The guardrails are:

| Guardrail | What it means |
| --- | --- |
| ✅ Dry run first | `--dry-run` prints the plan without writing changes. |
| ✅ Hardware-adaptive choices | GB10 exposes UMA memory/display/firmware choices; PCIe RTX systems expose persistence, storage, headless/services, clock, and power choices; generic Linux receives safe storage and memory-map baselines plus clearly optional headless/service choices; Apple Silicon exposes optional `macheadless`, the recommended opt-in GPU ceiling, and explicit Mac experiments. Only low-impact baseline items are automatic. |
| ✅ Bounded values | CPU, GPU, memory, watermark, read-ahead, display, service modes, GPU indices, power limits/caps, shared-memory ceilings, and PCIe clock ceilings are validated before any mutation; NVIDIA power is checked against each VBIOS-reported range, AMD power caps against driver/vBIOS limits, and clock ceilings against driver-reported maxima where available. |
| ✅ No package purges | Services are disabled, not masked; desktop packages are never removed. |
| ✅ Access-loss choices explicit | Guided setup leaves `headless` and service reduction off until you enable them; `headless` refuses machines without detected SSH recovery unless `--force` is explicit. |
| ✅ Firmware separated | Firmware is never part of `setup`; it requires a deliberate irreversible command plus confirmation or `--yes`. |
| ✅ Boot persistence disclosed | Final review names the persistent systemd/UEFI/sysctl/modprobe path or runtime-only behaviour and warns which targets need reboot to apply or undo. |
| ✅ Rollback state | First-observed values and managed configuration snapshots are stored owner-only in `/var/lib/dgxgb10tweak/state.json` on Linux or `/var/db/systemoptimiser/state.json` on macOS so rollback can restore them. |
| ✅ Interrupt rollback | Ctrl+C during apply attempts to undo the interrupted invocation before exiting; failed cluster applies roll back completed peers best-effort and print manual recovery commands for incomplete hosts. |
| ✅ Uncapped/restorable presets | CPU and GPU can be returned to an uncapped state; per-GPU power and clock originals are recorded before experiments. |
| ✅ EFI care | Display-request immutable flags are restored after writing. |
| ✅ Remote cleanup | Remote copies are temporary and deleted after use; SSH requires existing host-key trust rather than silently accepting unknown keys. |
| ✅ Static safety scan | RepoBeagle scans `main`, release branches, tags, and pull requests, then publishes a signed report/badge. |
| ✅ Consent-based updates | Stable interactive builds check the official GitHub repo, syntax-check the downloaded executable, and never install without approval. Development builds skip that check. |
| ✅ No telemetry | The utility does not collect analytics or upload local system data; see [PRIVACY.md](PRIVACY.md). |

Still read the trade-offs. `headless`, service reduction, the OOM guard, firmware, display memory, GPU clocks, and power limits can change how you access, cool, or use the machine.

<a id="guided-tui"></a>

</details>

## 🖥️ Guided TUI

On a normal terminal, `setup` opens the TUI:

| Key | Action |
| --- | --- |
| ↑ / ↓ | Move through recommendations |
| ← / → | Tune CPU, GPU, memory, OOM policy, display, service, or power values |
| Space | Toggle a recommendation |
| ● / ○ symbols | Filled rows are default-on recommendations; hollow rows are optional trade-offs |
| `b` | Toggle per-step memory/telemetry benchmarks and optionally enter your inference command |
| `t` | Cycle detected SSH GB10 targets |
| `c` | Toggle cluster mode using trusted discovered peers and/or typed hosts |
| `i` | Type one host, a comma-separated host/IP list, or `local` |
| `v` | Set or clear an optional SSH relay/bastion host |
| `p` | Set or clear a remote sudo password for key-authenticated SSH |
| `L` | Include or exclude this machine in cluster mode |
| `?` | Open the in-TUI key help |
| Enter | Review the exact target(s), warnings, and selected steps before applying |
| `q` | Quit before mutation |

Trusted SSH peer discovery runs in the background, so the menu opens immediately and updates when discovery finishes. Typed single-host targets are probed before the menu is used; the recommendations and experimental choices adapt to GB10, PCIe RTX, generic Linux/AMD, or Apple Silicon capability rather than the controller's hardware. Bare IPs are checked for SSH before prompting for a username/password. Enter never mutates immediately: it opens a final review of the exact target list, tuned values, warnings, and steps. During apply, an indeterminate spinner, per-step status, current cluster host, and bounded live output replace the raw shell drop; Ctrl+C is explained as stop-after-current-step plus rollback. Colour is used sparingly for hierarchy and state. Small terminals use compact branding/rules or fall back to plain yes/no prompts with the same choices, inline value customisation, and final review.

## 🎯 Recommendation profiles

The guided interface uses a heavy visual hierarchy rather than one undifferentiated list: `●` marks the platform's default-on recommendation, `○` marks an optional high-impact or convenience trade-off, and `Experimental…` stays separate. `Recommended` means the best-supported bounded, reversible starting point for that detected platform; it is not a promise that one preset wins on every workload. Use `B`/Bench for before-and-after evidence before deciding whether optional or experimental tuning earned its place.

| Detected setup | Automatic low-impact baseline | Default-on recommendation | Optional high-impact choices | Measurement-gated experiments |
| --- | --- | --- | --- | --- |
| GB10 / DGX Spark | `time` + 8192 KiB storage read-ahead | CPU 3000 MHz, GPU 2200 MHz, memory reserve 512 MiB/watermark 100, display Auto for desktop or 0.5 GiB when headless is chosen | Headless boot, idle-service reduction, DGX Dashboard removal | THP, UMA memory guard, coherent NUMA driver mode, CPPC/CPPC energy preference, Linux power profile |
| PCIe NVIDIA / RTX Linux | 8192 KiB storage read-ahead | NVIDIA persistence daemon when that driver unit is detected | Headless boot, idle-service reduction | Power limit, clock ceiling, THP, Linux power profile |
| Generic Linux, including AMD/Intel systems | 8192 KiB storage read-ahead | No additional universal recommendation | Headless boot, idle-service reduction | THP, Linux power profile, AMD power/cap/shared memory, Intel xe power cap only when the hardware interface is detected |
| Apple Silicon macOS | None | No automatic recommendation | `macheadless` always-on power behaviour only when `pmset` reports support | `macpower` charger mode and `macgpu` wired-memory ceiling only when supported |
| Unknown or unsupported | None | No mutation recommended until identified | None | None |

The same profile appears in the TUI, fallback wizard, final review, and noninteractive dry-run/apply plan. Experimental values are labelled as starting points rather than universal presets.

<a id="linux-and-ssh-targets"></a>

## 🌐 Linux and SSH targets

<details>
<summary><strong>🌐 Linux platforms and remote SSH targets — full detail</strong></summary>

Run as your normal user for remote control so OpenSSH uses your keys/agent, not root's:

```bash
systemoptimiser setup --host user@dgx-spark
systemoptimiser status --host user@dgx-spark

# Bare IP: checks port 22, then uses --ssh-user or your current username.
systemoptimiser setup --host 192.168.1.20 --ssh-user nvidia

# Optional password auth; the password is prompted hidden, never a CLI argument.
systemoptimiser setup --host 192.168.1.20 --ssh-user nvidia --ssh-password
```

<p align="center">
  <img src="docs/screenshots/tui-remote.gif" width="76%" alt="typed SSH host entry and adaptive target review">
</p>

Password mode requires `sshpass` on the controller only (`sudo apt install sshpass` on Ubuntu). The password is not written to disk, shell history, logs, or the remote copy. Blank password uses keys/agent. Bare-IP detection honours explicit `[host]:port` targets and SSH-config custom ports, warns when SSH is not reachable, and otherwise uses the standard port 22. All systemoptimiser SSH paths use strict host-key checking: for a new target, first run normal `ssh user@host`, verify its fingerprint, and then rerun systemoptimiser.

Remote targets may be supported GB10 or PCIe NVIDIA/RTX Linux machines, generic Linux machines for compatible generic targets, or Apple Silicon Macs for optional `macheadless` or explicit `macgpu`/`macpower`. The remote probe detects the platform and capabilities before mutation; the copied payload then applies the same hardware gating as a local run. Automatic SSH discovery includes only positively identified local-AI platforms (GB10/NVIDIA, Apple Silicon, AMD GPU, or Intel xe power-capability hosts) and never plain unknown/generic Linux machines; typed `--hosts` entries can additionally be generic Linux machines for compatible generic targets.

Remote mode copies `systemoptimiser` to a temporary file, runs the selected command there with root privileges (`sudo` for ordinary users, directly for a root SSH login), then deletes the copy. In the TUI it uses non-interactive sudo for key auth, or the entered SSH password as the sudo password. If those differ, press `p` in the TUI or pass `--sudo-password` to enter a separate remote sudo password; otherwise run a normal non-TUI apply so sudo can prompt.

### Cross-Spark detection and sync

`systemoptimiser cluster` inspects the local ConnectX fabric heuristically (standalone/unlinked, likely direct/switchless, likely switched, or unknown) and lists trusted GB10 peers already present in SSH config/known_hosts. It does not scan arbitrary networks and uses strict existing host-key trust during discovery. Manual and relay targets also use strict existing host-key trust. For a new machine, connect once with normal `ssh user@host`, verify the fingerprint, then rerun systemoptimiser.

The low-friction path is the TUI: press `c` to use discovered trusted peers, or press `i` and enter a comma-separated list such as `spark2,spark3,user@192.168.100.12`. Bare IPs use `--ssh-user` or your current username. On a GB10 controller, TUI cluster mode includes that machine as the first target so one reviewed selection is applied everywhere in one shot. Every host is probed and green-lit before any mutation.

The equivalent CLI forms are:

```bash
# Discovered trusted peers only; run as the user who owns the SSH keys/agent.
systemoptimiser apply cpu gpu memory storage --cluster --dry-run --yes
systemoptimiser apply cpu gpu memory storage --cluster --yes

# Explicit hosts; the local machine first, then both peers.
# This needs root for the local apply while preserving the user's SSH key/agent trust.
sudo -E systemoptimiser apply cpu gpu memory storage --include-local --hosts spark2,spark3 --yes

# Bare IPs use --ssh-user or the current username.
systemoptimiser apply cpu gpu memory storage --hosts 192.168.100.11,192.168.100.12 --ssh-user nvidia --yes
```

Hosts are processed one at a time. The first failure stops the sync and previously completed hosts are rolled back best-effort in reverse order; any incomplete rollback prints the exact manual recovery command. Mixed GB10/RTX batches are refused for platform-specific plans because one clock, memory, display, power, or firmware plan cannot safely describe both architectures; run those platforms separately. Mixed Apple/Linux batches are even more constrained because almost no mutation is meaningfully shared. Only clearly generic targets may be shared across mixed hosts, and target/capability compatibility is green-lit per host before any machine is changed. Cluster/multi-host mode uses existing key/agent trust only; use `--host` for password or one-off custom targets. Peer-only runs do not need controller root because the remote payload elevates on each target. Noninteractive/TUI runs require passwordless sudo on each non-root target or a verified shared remote sudo password entered with `p`/`--sudo-password`; root SSH targets run directly, and interactive CLI runs warn when sudo may prompt. `--include-local` does need controller root; if `sudo -E` does not preserve your agent or host trust in your environment, use peer-only mode and apply locally separately.

If peers are reachable only through one bastion Spark, use OpenSSH ProxyJump relay mode:

```bash
systemoptimiser apply cpu gpu memory storage --hosts spark2,spark3 --ssh-via user@relay-spark --yes
```

The relay is green-lit first, then every target is probed through it. `systemoptimiser` is still copied only to temporary files on the final targets; the relay does not need the utility installed and does not become an unattended cluster agent. This keeps the trust boundary explicit while giving the one-command operational experience.

<a id="verify-with-an-agent-first"></a>

</details>

## 🤖 Verify with an agent first

If you do not want to install or run the executable directly, give the whole repository to your coding agent and ask it to follow [AGENTS.md](AGENTS.md). Copy this prompt:

```text
Audit https://github.com/0xWhiteMage/DGX-Spark-GB10-SystemOptimiser as a safety review before I use it on my DGX Spark/GB10. Read AGENTS.md and the whole repository. Inventory every system change and network/SSH operation, check for malicious intent or hidden behaviour, compare the implementation with the documentation and rollback claims, and explain the benefits, trade-offs, reboot requirements, and risks in plain language. Run only read-only/local validation. Do not install or apply anything until I explicitly approve the exact plan.
```

The agent should stop after verification unless you explicitly approve an apply plan. This path does not require installing `systemoptimiser`.

## 📋 Commands

<details>
<summary><strong>📋 Full command reference</strong></summary>

| Command | Meaning |
| --- | --- |
| `systemoptimiser status` | Read-only hardware/platform status, GPU inventory/capability, firmware/fan/CPPC on GB10, and ConnectX-7 topology diagnostics; add `--host user@spark` for SSH. |
| `systemoptimiser doctor` | Read-only GPU, PCIe-link, AI-capability, firmware, memory, memory-saving opportunity, idle-power opportunity, fan, OOM, display-support, network issue checks, and saved benchmark evidence. |
| `systemoptimiser bench` | Run the lightweight memory-copy/telemetry benchmark, optionally wrapping your own inference benchmark command. |
| `systemoptimiser cluster` | Detect local fabric topology and trusted GB10 SSH peers. |
| `sudo systemoptimiser` / `sudo systemoptimiser setup` | Open the guided TUI and apply the chosen setup after review. |
| `sudo systemoptimiser apply cpu gpu` | Apply only selected tweaks; comma-separated target lists such as `cpu,gpu` are also accepted. |
| `sudo systemoptimiser reset cpu` | Restore the recorded original CPU values. |
| `sudo systemoptimiser clean` | Drop caches and compact memory once. |
| `sudo systemoptimiser undo` | Best-effort rollback of the setup. |
| `sudo systemoptimiser firmware` | Refresh and apply LVFS firmware updates on supported GB10 systems; refused on PCIe RTX. |

`reset`, `undo`, and `revert` are aliases. Remote rollback is available with `--host`, for example `systemoptimiser reset cpu --host user@spark`.

Rollback is baseline restoration rather than generation-by-generation undo: reapplying a target does not stack intermediate states, and resetting it restores the earliest recorded pre-systemoptimiser values. This conservative behaviour is intentional because later overlapping memory/OOM ownership cannot always be attributed safely.

<a id="benchmark-evidence"></a>

</details>

## 📈 Benchmark evidence

<details>
<summary><strong>📈 How the measure-everything evidence loop works — before/after proof per change</strong></summary>

`bench` is a separate lightweight measurement workflow rather than part of read-only `doctor`. It always runs a small memory-copy test and samples available telemetry such as system temperature, fan speed, memory headroom, and NVIDIA/AMD GPU power/temperature/utilisation/clock/memory use when the driver exposes them. It does not pretend that memory-copy bandwidth is LLM decode throughput.

For real tokens/s, supply your own inference benchmark command. The optimiser deliberately does not choose llama.cpp, Ollama, vLLM, MLX, ROCm, or another runtime for you. Treat the command as a self-contained measurement: background children started in its process group are stopped when the measurement exits so they cannot contaminate later measurements. The command should print one of these forms:

```text
tokens_per_second=42.5
42.5 tokens/sec
{"tokens_per_second": 42.5}
42.5
```

Examples:

```bash
# Lightweight built-in memory/telemetry measurement only; unsaved without sudo.
systemoptimiser bench

# Built-in telemetry plus one user-supplied inference run, saved for doctor.
sudo systemoptimiser bench --benchmark-command 'your-inference-benchmark-command'

# Measure immediately before and after each applied target.
sudo systemoptimiser apply power --benchmark --benchmark-command 'your-inference-benchmark-command'

# Review the latest saved evidence without changing anything.
systemoptimiser doctor
```

Use `--benchmark-runs 3` when the inference command is short enough; noisy single runs should not decide rollback. Benchmarking adds load. A command supplied to `bench` or `apply` runs as the sudo-invoking user when available and otherwise inherits the optimiser's privileges, so use a trusted command and do not embed secrets; the command may be visible in process lists while running. sudo may use a restricted `PATH`; if your benchmark tool lives in a user-local directory, use its absolute path or prefix the command with `PATH="$HOME/.local/bin:$PATH"`. Only the command hash and measurements are saved. Completed target measurements are saved incrementally so an interrupted apply still leaves usable evidence; evidence is historical and is not automatically invalidated by later rollback or manual changes. Boot-, power-cycle-, or service-restart-dependent targets such as RTC/time-latch prevention, display memory, headless boot, coherent-memory mode, CPPC, AMD memory, kdump, service protection, and firmware are marked honestly rather than given a misleading immediate after-measurement. Sequential before/after numbers are evidence, not proof: thermals, memory pressure, runtime state, and previous targets can confound attribution. On SSH/multi-host applies, evidence is stored on each target rather than aggregated on the controller; remote targets are applied in separate safety invocations, but stable report identifiers combine those invocations into one per-host before/after report.

<p align="center">
  <img src="docs/screenshots/doctor-evidence.png" width="76%" alt="doctor showing saved before-and-after benchmark evidence">
</p>

</details>

## 🧪 Experimental optimisations

<details>
<summary><strong>🧪 Experimental optimisations — evidence, risks, and acknowledgement flow</strong></summary>

Experimental techniques are **separated from the stable setup** and are always off by default. In the TUI, open them with `X` or the `Experimental…` row; each selection shows its evidence level and risk before it is added, and the final review repeats the warning before anything is applied. Small-terminal fallback mode first asks whether you want to review experiments rather than forcing you through them.

The evidence rule is explicit: vendor documentation or reproducible cross-system evidence can support a normal recommendation; weaker, single-system, version-sensitive, or incomplete evidence stays experimental; read-only diagnosis may arrive earlier because it does not mutate the machine.

<p align="center">
  <img src="docs/screenshots/tui-experimental.gif" width="76%" alt="experimental optimisation evidence and acknowledgement flow">
</p>

### Implemented experimental toggles

| Toggle | Benefit | Trade-offs and rollback | Evidence and credit trace |
| --- | --- | --- | --- |
| `power` (PCIe NVIDIA) | May improve performance-per-watt, thermals, acoustics, or sustained throughput | Too low can severely reduce inference speed; decode and prefill respond differently. Applies immediately and persists through systemd until reset; rollback restores first-recorded per-GPU limits. | [Detailed RTX 5090 power/clock measurements](https://github.com/adrienbrault/qwen3.8-27b-rtx5090/blob/main/bench/results/r208-gpu-power-limits.md), [two-RTX-3090 vLLM power study](https://github.com/konon4/vllm-rtx3090-power-study), and the broader [v0.4 evidence matrix](docs/v0.4-local-ai-evidence.md). |
| `gpu` graphics clock ceiling (PCIe NVIDIA) | May improve efficiency or benchmark consistency | Removes burst boost unconditionally; can cost more decode speed than a power cap or increase idle power. Applies immediately and persists through systemd until reset; rollback restores per-GPU recorded clocks where available. | [NVIDIA clock-locking documentation](https://docs.nvidia.com/deploy/nvidia-smi/) plus the RTX measurements above. |
| `intelpowercap` (Intel xe) | May improve tokens per watt, temperatures, and acoustics on supported Intel GPUs | Too low can sharply reduce prompt/generation speed; firmware may clamp arbitrary values; support exists only on particular xe platforms. Immediate rollback of the recorded microWatt value. | [Linux kernel xe hwmon sysfs ABI](https://www.kernel.org/doc/Documentation/ABI/testing/sysfs-driver-intel-xe-hwmon), [Intel Xe performance checklist](https://dgpu-docs.intel.com/configuration-and-optimization/performance-resources.html), and credit to [BarzinL/arc-a770-pytorch-notes](https://github.com/BarzinL/arc-a770-pytorch-notes) for the xe-versus-i915 measurement trail. Intel-specific AI benefit evidence remains limited, so this stays experimental. |
| `thp` | `never` may reduce fragmentation/allocation stalls; `madvise` lets applications opt in; `always` is available only as an explicit high-risk comparison mode | Hugepages can regress bandwidth, increase allocation latency, fragmentation, or memory pressure. `always` is especially risky. Applies immediately, persists through tmpfiles, and rollback restores the exact recorded enabled/defrag modes. | [Linux THP documentation](https://docs.kernel.org/admin-guide/mm/transhuge.html), [Tensward hugepage measurement](https://tensward.com/blog/huge-pages-llama-cpp), and credit to ggml/llama.cpp contributors in [PR #32758](https://github.com/ggml-org/llama.cpp/pull/32758) and [PR #34060](https://github.com/ggml-org/llama.cpp/pull/34060). Harness-specific flags are not installed; only the kernel mode is exposed. |
| `macgpu` | Can keep larger models GPU-resident on Apple Silicon | Can starve macOS/applications when used and increases memory pressure; persists at boot until reset; rollback restores the recorded value and removes or restores the LaunchDaemon. | [Apple MLX `set_wired_limit` documentation](https://ml-explore.github.io/mlx/build/html/python/_autosummary/mlx.core.set_wired_limit.html). |
| `macpower` | High Power can improve sustained throughput, while Low Power can reduce charger energy/heat/noise | High Power uses more energy; Low Power can substantially reduce throughput; unsupported hardware may reject explicit modes; rollback restores recorded charger mode. | [Apple Power Modes documentation](https://support.apple.com/en-us/101613) plus independent measurements in the evidence matrix. |
| `amdpower` | `high` can roughly double generation throughput on affected Strix Point iGPU systems; `auto` restores dynamic idle behaviour and `low` forces lower energy use | `high` increases heat/noise/idle power/battery drain, while `low` can sharply reduce inference speed; normally resets at reboot and rollback restores exact per-card modes. Positive integrated-memory topology is required unless `--force` is explicit. | [Reproducible Radeon 890M measurement](https://github.com/ggml-org/llama.cpp/discussions/27051) and [gfx1150 benchmark harness](https://github.com/chris-youngblut-solutions/gfx1150-bench). |
| `amdpowercap` | May improve tokens per watt, temperatures, and acoustics with a small decode cost | Too low can sharply reduce prompt processing; card/cooling/model/phase-specific. Immediate microWatt rollback. | [Linux AMD power/thermal sysfs documentation](https://docs.kernel.org/gpu/amdgpu/thermal.html) and credit to [szafranski/rx7900xtx-qwen3.8-27b-tuning](https://github.com/szafranski/rx7900xtx-qwen3.8-27b-tuning/). |
| `amdmem` | Can expose much more unified memory to large models on RDNA3.5/Ryzen APU systems | Boot configuration, possible initramfs regeneration, reboot, global TTM side effects, and memory-pressure risk; rollback needs another reboot. Mixed/discrete/unreported AMD topology and kernels without established RDNA3.5 support are refused unless `--force` is explicit. | [AMD RDNA3.5 shared-memory guidance](https://rocm.docs.amd.com/en/latest/reference/system-optimization/rdna3-5.html), plus credit to Omarchy for the mixed-GPU regression evidence in [PR #22049](https://github.com/omacom/omarchy/pull/22049). |
| `linuxpower` | `performance` can avoid severe power-saver prompt/generation slowdowns; `balanced`/`power-saver` can reduce energy use | `performance` costs more power/heat/noise/battery, while power-saver can severely reduce inference speed; desktop policy may retake ownership. Refused when Omarchy, TuneD, auto-cpufreq, or TLP owns policy; rollback restores recorded profile. | [Framework/Ryzen AI platform measurements](https://www.phoronix.com/review/framework-13-ryzen-ai-power/6), [TuneD documentation](https://github.com/redhat-performance/tuned), and [Omarchy power documentation](https://omarchylinux.org/hardware/battery-power/). |
| `oom` | Pressure-aware reclaim and careful workload termination on GB10 | May terminate the selected GPU workload; physically unvalidated here. Rollback restores service/config state. | New GB10 userspace mitigation; evidence remains limited, so it remains experimental. |
| `driver` | May avoid specific CUDA weight-loading stalls on affected GB10 systems | Initramfs change and reboot; rollback needs another reboot. | Community-reported workaround; exact kernel/driver validation is required. |
| `cppc` | May correct CPU frequency-floor behaviour on affected GB10 kernels | Initramfs change and reboot; unsupported kernels are skipped. | [Linux CPPC sysfs documentation](https://docs.kernel.org/admin-guide/acpi/cppc_sysfs.html) plus hardware-specific reports traced in the evidence matrix. |
| `cppcepp` (GB10) | Can tell active autonomous CPPC to prefer energy-efficient CPU frequencies, especially at idle/light load | Immediate but runtime-only; higher values can reduce CPU/inference responsiveness; requires active autonomous CPPC and exact per-CPU rollback. | NVIDIA kernel-patch evidence exposes `energy_perf` as a 0–255 performance/energy-saving preference, but independent idle-power measurements remain limited, so it stays experimental. |

These are not part of normal `setup`. Inspect first, then opt in explicitly, for example:

```bash
# Kernel memory behaviour: never, application-opt-in madvise, or high-risk always.
sudo systemoptimiser apply thp --thp-mode madvise --dry-run --yes
sudo systemoptimiser apply thp --thp-mode madvise --yes
sudo systemoptimiser reset thp

# Intel xe GPUs exposing power1_max/power1_rated_max.
sudo systemoptimiser apply intelpowercap --intel-power-cap 80% --dry-run --yes
sudo systemoptimiser apply intelpowercap --intel-power-cap 80% --yes
sudo systemoptimiser reset intelpowercap
```

### Memory headroom reality

`macheadless` does **not** reduce memory use: it changes only macOS power/availability behaviour, while the graphical stack remains installed. macOS also has no supported GUI-free headless edition or safe global “reduce RAM” switch; compressed memory and file caches are managed automatically because completely free RAM is not inherently faster. Windows is not a supported tuning target, and Microsoft documents memory compression/page combining plus WDDM shared-memory limits as OS/driver-managed behaviour rather than safe cross-vendor tuning switches.

On Linux, the highest-confidence memory-saving levers are the existing explicit `headless`, `services`, GB10 `display`, and `kdump` choices. `doctor` now reports measured memory used by optional managed services, whether graphical startup is still enabled, crashkernel reservation, and GB10 display reservation so the saving is visible before making the access/crash-diagnostic trade-off. GPU memory overhead is mostly model, runtime, KV-cache, batching, and driver ownership rather than a safe operating-system preset; changing it globally would risk breaking inference quality or runtime behaviour. zram/zswap can compress pages only after memory pressure pushes them towards swap; they do not make active model memory smaller, consume CPU, and remain workload-specific, so v0.4 keeps them read-only rather than pretending they are universally safe performance wins.

| Platform | Highest-confidence memory headroom levers | Deliberately not automated |
| --- | --- | --- |
| GB10 / DGX Spark Linux | `display` 0.5 GB for headless servers, `headless`, `services`, and explicit `kdump` | patched NVIDIA UVM memory savers, display-carveout hacks, automatic zram/zswap/swappiness changes |
| PCIe NVIDIA Linux | `headless`, `services`, and explicit `kdump` where crashkernel memory exists | memory overclocking, persistent memory-clock locks, ASPM/boot flags, driver/GSP/IOMMU weakening |
| Generic AMD/Intel Linux | `headless`, `services`, and explicit `kdump` where crashkernel memory exists | global NUMA pinning, firmware VRAM carve-out mutation, automatic zram/zswap/swappiness changes |
| Apple Silicon macOS | No memory-reduction target; `doctor` reports swap/compressed memory, while `macgpu` is a capacity ceiling rather than a memory saving | GUI removal, SIP/kernel/persistence hacks, treating `macheadless` as memory saving |
| Windows | Unsupported; no target | memory compression/page combining/WDDM shared-memory changes because Microsoft documents these as OS/driver-managed |

### Idle power and energy reality

There is no safe universal “lower idle power” preset. `doctor` now separates the reversible choices that already exist from measures whose evidence is insufficient or whose access/device regressions are not acceptable. Power caps mainly reduce energy under load; idle savings usually depend on device power states, cable/link state, operating-system policy, and whether the machine is actually idle.

| Platform | Safely exposed in v0.4 | Honest limits and diagnostics |
| --- | --- | --- |
| GB10 / DGX Spark | `headless`/`services`/`display`/`kdump` can reduce memory and some idle work; explicit `linuxpower`, `wifi --wifi-power on`, and experimental `cppcepp` are available with trade-offs | ConnectX-7 hotplug is automatic in supported DGX OS releases: NVIDIA reports up to 18 W saved only when the cable is absent, and NVIDIA forum guidance says there is no supported disable while the cable remains plugged. `doctor` reports whether the hotplug support and powered-down-looking state are detected, without forcing removal. |
| PCIe NVIDIA / RTX Linux | explicit `power`, clock-ceiling experiments, `linuxpower`, and `wifi --wifi-power on` | Persistence trades a small idle cost for lower repeated initialisation latency. Fixed clocks can increase idle power; power caps do not necessarily bind during memory-bound decode. Measure watts and tokens/s together. |
| Generic AMD/Intel Linux | `linuxpower`, AMD power/cap controls, and Intel xe power cap when hardware interfaces exist | `amdpower auto` is dynamic idle behaviour, `low` can sharply reduce inference speed, and high performance modes increase idle power. Kernel/platform ownership varies, so no universal frequency or ASPM policy is applied. |
| Apple Silicon macOS | `macpower low` can reduce charger energy/heat/noise; `macheadless` is availability, not power saving | Low Power can substantially reduce sustained throughput. Battery policy is unchanged, and unsupported models may reject explicit modes. |
| Windows | Unsupported; no target | Vendor power/memory behaviour is OS/driver-managed and outside this utility's supported evidence boundary. |

Not automated: powertop auto-tune, PCIe ASPM/boot flags, USB autosuspend, disk spindown, fan control, or forcibly removing a cabled ConnectX-7 adapter. Those can break input devices, links, storage latency, thermal safety, or cluster connectivity without enough cross-system evidence. Use `bench`/`apply --benchmark` and wall-power or vendor telemetry before keeping any energy preference.

### Evidence-limited diagnostics and still-deferred candidates

| Area | Current v0.4 behaviour | Why it is not a blind mutation | Evidence and credit trace |
| --- | --- | --- | --- |
| zram/zswap/swappiness | `doctor` reports swappiness, swap use, zswap state/pool, zram devices, and measured service/crashkernel/display-memory opportunities. | Wrong swappiness/cache-pressure values can push work to slow disk, waste CPU on compression, or have no effect once the system reaches equilibrium. Compression does not shrink active model memory. | [Linux VM sysctl documentation](https://kernel.org/doc/html/latest/admin-guide/sysctl/vm.html), [zram](https://docs.kernel.org/admin-guide/blockdev/zram.html), [zswap](https://docs.kernel.org/admin-guide/mm/zswap.html), and credit to the [Cuttle UMA laptop study](https://blog.cuttle.af/laptop-gpu-offload/), which found zram essential while swappiness/cache-pressure changes plateaued. |
| Windows memory/GPU overhead | Documented as unsupported/advisory-only. | Microsoft documents memory compression and page combining as memory-saving memory-manager features, while WDDM/VidMm shared-memory limits are calculated by the OS/driver; there is no safe cross-vendor reduction target for this utility. | [Microsoft MMAgent documentation](https://learn.microsoft.com/en-us/powershell/module/mmagent/enable-mmagent) and [WDDM graphics-memory calculation](https://learn.microsoft.com/en-us/windows-hardware/drivers/display/calculating-graphics-memory). |
| cgroup `dmem` and crash forensics | `doctor` reports whether Linux exposes device-memory accounting regions and whether core-dump capture is configured. | Empty `dmem` capacity means current drivers do not expose cgroup-containable device memory; installing or widening crash capture has privacy, storage, and support-policy consequences, so it is not changed automatically. | [Linux cgroup v2 `dmem` documentation](https://www.kernel.org/doc/html/v6.17/admin-guide/cgroup-v2.html#dmem), [blackbox GB10 failure-forensics evidence](https://github.com/lcasarin-maker/blackbox), and [gpu-oom-guard unified-memory incident evidence](https://github.com/ktaolab/gpu-oom-guard). |
| NUMA/CPU/IRQ locality | `doctor` reports GPU PCI NUMA nodes on multi-node systems and warns that affinity is service-specific. | Pinning the wrong process, IRQs, or memory can reduce throughput or interfere with desktop/server ownership. A generated service template would need to know the user's inference service, so it is not automated under the no-harness rule. | [NVIDIA Dynamo NUMA binding](https://docs.nvidia.com/dynamo/dev/cli/operations/numa-binding), [TensorRT-LLM CPU affinity guidance](https://nvidia.github.io/TensorRT-LLM/deployment-guide/configuring-cpu-affinity.html), and credit to [Eunomia's eBPF CPU-noise measurement](https://eunomia.dev/blog/2026/05/24/measuring-cpu-noise-in-gpu-inference-with-ebpf/). |
| Harness/runtime presets | Documented as application-owned advice only. | llama.cpp, Ollama, vLLM, MLX, OpenVINO, and other runtimes have different flags, versions, model formats, and ownership rules. Including one fairly would require maintaining all of them, so this project deliberately does not install runtime presets. | Runtime-specific measurements remain linked in [docs/v0.4-local-ai-evidence.md](docs/v0.4-local-ai-evidence.md) for users who own those services. |
| Intel xe power benefit | `intelpowercap` is implemented because the kernel interface is vendor-documented and reversible, but remains experimental. | There is not yet enough independent Intel-specific local-AI throughput evidence to call it a normal recommendation. | xe ABI/Intel checklist/Arc measurement credits above. |

Higher-risk research leads are still **not automated**: alternative 64 KiB kernels, patched `nvidia-uvm` memory savers, display-carveout reclaim, automatic fan control, CPU isolation/IRQ affinity as a global policy, zswap redesigns, vBIOS/ReBAR mutation, kernel-module tensor unlocks, undervolt/overclock offsets, AMD `pp_od_clk_voltage`/OverDrive clock-voltage control, `ppfeaturemask` unlocking, memory overclocking, fan-speed policies, PCIe ASPM/boot flags, GSP firmware changes, IOMMU weakening, automatic driver upgrades, global ROCm/HIP/RADV environment variables, BIOS memory carve-out mutation, and universal wattage presets. They carry boot, firmware, security, conflicting-evidence, or workload-specific risks that are not appropriate for a one-click experimental toggle yet.

<a id="tuning-reference"></a>

</details>

## 🎛️ Optimisation breakdown

<details>
<summary><strong>🎛️ Every optimisation, one dropdown each — what, benefit, trade-offs, restore</strong></summary>

Platform gating is deliberate: `time`, `cpu`, `memory`, `oom`, `display`, `driver`, `cppc`, and `cppcepp` are GB10/UMA-specific and are refused elsewhere. PCIe RTX systems use `storage`, `memmap`, `persistence`, `headless`, and `services` as the stable plan; `gpu` clock ceilings and `power` remain explicit experiments there. Generic Linux receives `storage` and `memmap` as stable defaults plus clearly generic experiments/capabilities such as `linuxpower` when supported. Apple Silicon accepts only optional `macheadless` and explicit `macgpu`/`macpower`; AMD systems expose `amdpower` and `amdpowercap` only when the relevant AMD sysfs capabilities exist; `amdpower` additionally requires positive integrated-memory topology unless `--force` is explicit, and `amdmem` requires detected unified-memory integrated-GPU topology plus established RDNA3.5 kernel support unless forced.

Expand your platform, then the individual optimisation. Every entry names its benefit, trade-offs, customisation, and exact restore command.

<details open>
<summary><strong>🟢 GB10 / DGX Spark — unified-memory core</strong></summary>

<details>
<summary><strong>`time` — RTC write-latch prevention (automatic baseline)</strong></summary>

- **What it does:** Keeps NTP time through chrony but stops the kernel's periodic EFI RTC write associated with the GB10 clock-latch investigation.
- **Benefit:** Avoids a firmware write path implicated in GB10 clock-latch reports, without losing network time.
- **Trade-offs:** Low impact; automatic in every Linux setup.
- **Customise:** No user-facing values.
- **Restore:** `sudo systemoptimiser reset time` restores chrony config and prior time-service state.

</details>

<details>
<summary><strong>`storage` — persistent read-ahead (automatic baseline)</strong></summary>

- **What it does:** Raises sequential read-ahead to 8192 KiB on the root disk and persists it through a managed udev rule.
- **Benefit:** Large-model files load faster from disk; a production eight-Spark baseline and RTX evidence both support larger read-ahead for sequential model loads.
- **Trade-offs:** Slightly more aggressive read-ahead for small random reads; bounded and reversible.
- **Customise:** `--disk nvme0n1 --readahead 8192`
- **Restore:** `sudo systemoptimiser reset storage` restores the prior udev rule or removes the managed one, and restores recorded read-ahead.

</details>

<details>
<summary><strong>`cpu` — P-core clock cap</strong></summary>

- **What it does:** Caps only Cortex-X925 P-core scaling maximums at a recommended 3000 MHz with `schedutil`; E-cores are not capped.
- **Benefit:** Lower heat and steadier sustained throughput; below 2808 MHz threads migrate to E-cores, so the bound is deliberate.
- **Trade-offs:** Small peak-speed cost for CPU-bound work; requires `--force` below 2808 MHz.
- **Customise:** `--cpu 3000`, `--cpu uncapped`, `--governor performance`
- **Restore:** `sudo systemoptimiser reset cpu` restores recorded scaling min/max/governor values.

</details>

<details>
<summary><strong>`gpu` — locked clock ceiling</strong></summary>

- **What it does:** Applies a locked graphics-clock ceiling immediately and at boot; GB10 starting point 2200 MHz. On PCIe systems it can target `--gpu-index` and records per-GPU originals.
- **Benefit:** Lower heat/power with bounded frequency loss; benchmark consistency.
- **Trade-offs:** Removes burst boost unconditionally; can cost more decode speed than a power cap. Experimental on PCIe NVIDIA.
- **Customise:** `--gpu 1800`, `--gpu uncapped`, `--gpu-index 0,1`
- **Restore:** `sudo systemoptimiser reset gpu` restores recorded locked clocks or unlocks them, and restores/removes persistent units per the recorded originals.

</details>

<details>
<summary><strong>`memory` — watermark reserve and pressure watchdog</strong></summary>

- **What it does:** Gives kswapd a larger, steadier free-memory reserve (512 MiB floor, watermark scale 100, boost off) for sudden unified-memory GPU allocations, and runs a non-lethal pressure/fragmentation watchdog that reclaims file cache, compacts memory, and logs what it would kill.
- **Benefit:** About +2.0 GiB steadier headroom versus stock in the production eight-Spark baseline when combined with headless/display choices; reduces allocation-stall risk.
- **Trade-offs:** A larger reserve is memory no longer used for cache; bounds are validated.
- **Customise:** `--min-free-mb 512 --watermark 100`
- **Restore:** `sudo systemoptimiser reset memory` restores or removes recorded sysctl and watchdog files.

</details>

<details>
<summary><strong>`display` — UEFI display reservation</strong></summary>

- **What it does:** Requests the UEFI display-framebuffer reservation: 0.5 GB for headless servers, Auto for desktops. Applies at next boot.
- **Benefit:** Frees unified memory for models on headless servers.
- **Trade-offs:** Desktop use needs the Auto reservation; requires reboot to apply or undo; some firmware does not expose the variables.
- **Customise:** `--display auto` or `--display 0.5`
- **Restore:** `sudo systemoptimiser reset display` + reboot.

</details>

<details>
<summary><strong>`headless` — multi-user boot target</strong></summary>

- **What it does:** Boots without starting the graphical desktop; packages remain installed.
- **Benefit:** Frees memory and reduces idle power and background interruptions.
- **Trade-offs:** Local graphical login is gone after reboot — SSH or Ctrl+Alt+F2 terminal remains; refused without detected SSH recovery unless `--force` is explicit.
- **Customise:** `--keep-desktop` to opt out
- **Restore:** `sudo systemoptimiser reset headless` + reboot.

</details>

<details>
<summary><strong>`services` — idle service reduction</strong></summary>

- **What it does:** Disables unused desktop/background services (bluetooth, printing, snapd, dashboard, and similar) without purging packages, and schedules the daily firmware-metadata refresh.
- **Benefit:** Fewer background interruptions and a little memory/idle power back.
- **Trade-offs:** Those services stop working until re-enabled; extended mode disables more.
- **Customise:** `--services basic|standard|extended`
- **Restore:** `sudo systemoptimiser reset services` re-enables/starts previously enabled services and restores the fwupd schedule.

</details>

<details>
<summary><strong>`oom` — memory-pressure guard (optional, experimental)</strong></summary>

- **What it does:** Enables the watchdog's UMA-aware kill mode (swap-aware 3 GiB TERM / 1.5 GiB KILL backstop) and installs earlyoom only as a conventional-memory backstop with critical-service protection. NetworkManager, systemd-resolved, journald, logind, dbus, and earlyoom receive OOM protection; SSH deliberately does not, because child inference processes would inherit it.
- **Benefit:** A memory-exhausted GB10 otherwise dies silently — one documented incident required a power cycle; this terminates the guilty workload instead.
- **Trade-offs:** May terminate the selected GPU workload; physically unvalidated here; `--prefer` victim patterns stay explicit user policy.
- **Customise:** `sudo systemoptimiser apply oom`, `--oom-policy ram-only`
- **Restore:** `sudo systemoptimiser reset oom` restores prior earlyoom/watchdog state; the package remains installed.

</details>

<details>
<summary><strong>`driver` — coherent NUMA memory mode (experimental)</strong></summary>

- **What it does:** Optionally sets NVIDIA `NVreg_CoherentGPUMemoryMode=numa` or returns to the driver default.
- **Benefit:** May avoid specific CUDA weight-loading stalls reported on affected GB10 systems.
- **Trade-offs:** Initramfs change plus reboot; rollback needs another reboot; workload-specific community workaround.
- **Customise:** `sudo systemoptimiser apply driver --coherent-mode numa`
- **Restore:** `sudo systemoptimiser reset driver` + reboot.

</details>

<details>
<summary><strong>`cppc` — CPPC frequency fix (experimental)</strong></summary>

- **What it does:** Enables CPPC auto-selection (`auto_sel_mode=1`) only when the kernel exposes the parameter and it is currently disabled.
- **Benefit:** May correct CPU frequency-floor behaviour on affected GB10 kernels.
- **Trade-offs:** Initramfs change plus reboot; unsupported kernels are skipped.
- **Customise:** `sudo systemoptimiser apply cppc`
- **Restore:** `sudo systemoptimiser reset cppc` + reboot.

</details>

<details>
<summary><strong>`cppcepp` — CPPC energy preference (experimental, runtime-only)</strong></summary>

- **What it does:** Writes a 0–255 ACPI CPPC energy-preference value immediately when autonomous CPPC and per-CPU `energy_perf` controls are detected. Starting point `1` (conservative, near-performance).
- **Benefit:** Can prefer energy-efficient CPU frequencies at idle/light load.
- **Trade-offs:** Higher values can reduce CPU/inference responsiveness; runtime-only, resets at reboot.
- **Customise:** `sudo systemoptimiser apply cppcepp --cppc-epp 128`
- **Restore:** `sudo systemoptimiser reset cppcepp` restores exact per-CPU values.

</details>

<details>
<summary><strong>`firmware` — LVFS updates (manual only, no rollback)</strong></summary>

- **What it does:** Runs `fwupdmgr refresh` and `fwupdmgr upgrade` on supported GB10 systems.
- **Benefit:** Vendor firmware fixes, including thermal/fan behaviour.
- **Trade-offs:** Irreversible; never part of `setup`; requires its own deliberate confirmation.
- **Customise:** Interactive confirmation or explicit `--yes` at the firmware command.
- **Restore:** No rollback — firmware cannot be downgraded by this utility.

</details>

<details>
<summary><strong>`clean` — one-shot cache drop and compaction</strong></summary>

- **What it does:** Drops caches and compacts memory once before a large load.
- **Benefit:** A clean memory slate before loading a very large model.
- **Trade-offs:** Transient; caches rebuild. No persistent change.
- **Customise:** `sudo systemoptimiser clean` (`maintain` is an alias).
- **Restore:** Nothing to restore.

</details>


</details>

<details>
<summary><strong>🎮 PCIe NVIDIA / RTX — persistence, power, and clocks</strong></summary>

<details>
<summary><strong>`persistence` — NVIDIA persistence daemon</strong></summary>

- **What it does:** Enables `nvidia-persistenced` when that driver unit is detected.
- **Benefit:** Lower repeated GPU initialisation latency for inference servers.
- **Trade-offs:** A small idle-power cost — the GPU never fully uninitialises.
- **Customise:** `sudo systemoptimiser apply persistence`
- **Restore:** `sudo systemoptimiser reset persistence` restores the recorded service state.

</details>

<details>
<summary><strong>`power` — per-GPU power limit (experimental)</strong></summary>

- **What it does:** Validates user-selected watts or percentage against each GPU's VBIOS-reported power range, applies per-GPU limits immediately, and persists them through systemd using stable UUID/PCI selectors.
- **Benefit:** Performance-per-watt, thermal, acoustic, and sustained-throughput tuning — measured RTX studies found single-digit-percent decode cost for ~10% power saving in some configurations.
- **Trade-offs:** Too low can severely reduce inference speed; decode and prefill respond differently; board/cooling/workload-specific.
- **Customise:** `sudo systemoptimiser apply power --power-limit 280` or `--power-limit 85%`
- **Restore:** `sudo systemoptimiser reset power` restores first-recorded per-GPU limits.

</details>

<details>
<summary><strong>`gpu` clock ceilings on PCIe (experimental)</strong></summary>

- **What it does:** Per-GPU locked graphics-clock ceilings with `--gpu-index` targeting and boot persistence.
- **Benefit:** Efficiency or benchmark-consistency experiments on multi-GPU workstations.
- **Trade-offs:** Removes burst boost unconditionally; can cost more decode speed than an equivalent power cap — test power and clocks separately.
- **Customise:** `sudo systemoptimiser apply gpu --gpu 1800 --gpu-index 0`
- **Restore:** `sudo systemoptimiser reset gpu` restores recorded clocks where the driver exposes them.

</details>


</details>

<details>
<summary><strong>🍎 Apple Silicon macOS — headless power, wired memory, charger mode</strong></summary>

<details>
<summary><strong>`macheadless` — always-on headless power behaviour (optional)</strong></summary>

- **What it does:** Uses vendor `pmset` capabilities only: charger system sleep `0`, network wake where the Mac reports `womp`, and power-return where it reports `autorestart`/`autorestartatconnect`. Capability detection uses `pmset -g cap`, not hard-coded model identifiers.
- **Benefit:** A Mac Studio/Mac mini can act as an always-available inference server without a display attached.
- **Trade-offs:** Not a true headless macOS mode — no GUI-free edition exists; does not enable SSH/Remote Login; FileVault/login unlock remain your security decisions; power-return support is model/macOS-dependent; battery policy unchanged. Does not save memory.
- **Customise:** `sudo systemoptimiser apply macheadless`
- **Restore:** `sudo systemoptimiser reset macheadless` restores each recorded `pmset` value exactly.

</details>

<details>
<summary><strong>`macgpu` — wired-memory ceiling (recommended, opt-in)</strong></summary>

- **What it does:** Raises the macOS `iogpu.wired_limit_mb` ceiling immediately after validating memory headroom — MiB, percentage, or `default` — and re-applies it at boot through a managed RunAtLoad LaunchDaemon; refuses values leaving under 2 GiB and warns below the 8–16 GiB guidance band.
- **Benefit:** Larger models can stay GPU-resident under MLX instead of spilling or failing to load; documented in Apple's own MLX documentation.
- **Trade-offs:** Takes memory from macOS/applications when actually used; GPU-wired memory bypasses jetsam protection, so bound KV-cache growth in the inference software itself. A capacity unlock, not a speed tweak; never enabled automatically.
- **Customise:** `sudo systemoptimiser apply macgpu --mac-gpu-limit 80%`
- **Restore:** `sudo systemoptimiser reset macgpu` restores the first recorded value and removes or restores the LaunchDaemon.

</details>

<details>
<summary><strong>`macpower` — charger power mode (experimental)</strong></summary>

- **What it does:** Sets the charger power mode (`automatic`/`low`/`high`) through `pmset`; battery policy is never touched and unsupported Macs are refused.
- **Benefit:** High Power can improve sustained throughput on supported Macs; Low Power cuts charger energy/heat/noise.
- **Trade-offs:** High Power uses more energy; Low Power can substantially reduce throughput — measure first.
- **Customise:** `sudo systemoptimiser apply macpower --mac-power high`
- **Restore:** `sudo systemoptimiser reset macpower` restores the recorded charger mode.

</details>


</details>

<details>
<summary><strong>🔴 AMD Radeon / Ryzen — iGPU level, power cap, shared memory</strong></summary>

<details>
<summary><strong>`amdpower` — iGPU performance level (experimental)</strong></summary>

- **What it does:** Forces the AMD sysfs `power_dpm_force_performance_level` immediately for affected iGPU/local-AI workloads; requires positive integrated-memory topology unless `--force` is explicit.
- **Benefit:** `high` can roughly double generation throughput on affected Strix Point iGPU systems (reproducible Radeon 890M measurement).
- **Trade-offs:** `high` increases heat/noise/idle power/battery drain; `low` can sharply reduce inference speed; normally resets at reboot.
- **Customise:** `sudo systemoptimiser apply amdpower --amd-power high`; `--amd-device card0,card1`
- **Restore:** `sudo systemoptimiser reset amdpower` restores exact per-card modes.

</details>

<details>
<summary><strong>`amdpowercap` — board power cap (experimental)</strong></summary>

- **What it does:** Writes `power1_cap` within the driver/vBIOS-reported range; refuses cards without verifiable factory/current caps and never raises a card above its factory default. Accepts watts, percent, `minimum`, or `default`.
- **Benefit:** Tokens-per-watt, temperature, and acoustic tuning — one RX 7900 XTX log found ~2.2% decode cost for ~9.9% power saving at 272 W vs 303 W.
- **Trade-offs:** Too low can sharply reduce prompt processing; card/cooling/model/phase-specific; immediate, normally resets at reboot.
- **Customise:** `sudo systemoptimiser apply amdpowercap --amd-power-cap 90%`
- **Restore:** `sudo systemoptimiser reset amdpowercap` restores exact microWatt caps.

</details>

<details>
<summary><strong>`amdmem` — unified-memory TTM ceiling (experimental)</strong></summary>

- **What it does:** Writes a managed `/etc/modprobe.d/ttm.conf` TTM `pages_limit` for unified-memory Ryzen/RDNA3.5 systems, regenerating initramfs only when needed. Refuses mixed discrete/integrated topology, values above 90% of RAM or under 4 GiB left for the OS, and kernels without established RDNA3.5 support unless forced.
- **Benefit:** Exposes much more shared memory to large models — AMD documents this as preferable to permanent firmware carve-outs.
- **Trade-offs:** Boot configuration plus reboot; raises memory-pressure risk; global TTM side effects — an erroneous global raise measured a 25–30% multi-GPU ROCm slowdown on a discrete-card workstation.
- **Customise:** `sudo systemoptimiser apply amdmem --amd-memory-limit 65%`
- **Restore:** `sudo systemoptimiser reset amdmem` + reboot.

</details>


</details>

<details>
<summary><strong>🔵 Intel graphics — xe power cap</strong></summary>

<details>
<summary><strong>`intelpowercap` — xe sustained power limit (experimental)</strong></summary>

- **What it does:** Writes the xe PL1 sustained power cap through hwmon without exceeding the rated limit, supports PCI targeting, and refuses `0` because that disables the protection limit. Only when `power1_max`/`power1_rated_max` exist.
- **Benefit:** May improve tokens per watt, temperatures, and acoustics on supported Intel GPUs.
- **Trade-offs:** Too low can sharply reduce prompt/generation speed; firmware may clamp arbitrary values; support exists only on particular xe platforms; Intel-specific AI benefit evidence remains limited.
- **Customise:** `sudo systemoptimiser apply intelpowercap --intel-power-cap 80%`
- **Restore:** `sudo systemoptimiser reset intelpowercap` restores exact microWatt values.

</details>


</details>

<details>
<summary><strong>🐧 Cross-platform Linux — power profile, hugepages, access, hardening</strong></summary>

<details>
<summary><strong>`memmap` — memory-map ceiling raise (recommended, default-on)</strong></summary>

- **What it does:** Raises `vm.max_map_count` to 1048576 — the default upstream Linux itself adopted after the Valve/kernel-mm discussion — applying immediately and persisting through `/etc/sysctl.d/99-systemoptimiser-memmap.conf`.
- **Benefit:** vLLM-class serving stops hitting the older 65530 mmap ceiling still shipped by LTS kernels; the raise costs nothing because a ceiling allocates no memory until used.
- **Trade-offs:** None known; systems already above the value are left unchanged.
- **Customise:** Included automatically in guided/noninteractive setup on Linux.
- **Restore:** `sudo systemoptimiser reset memmap` restores the exact recorded value and removes the managed configuration.

</details>

<details>
<summary><strong>`linuxpower` — power-profiles-daemon profile (experimental)</strong></summary>

- **What it does:** Sets the current power-profiles-daemon profile (`performance`/`balanced`/`power-saver`) and restores the first recorded profile on rollback. Refused on Omarchy and when TuneD, auto-cpufreq, or TLP actively owns policy.
- **Benefit:** `performance` avoids severe power-saver prompt/generation slowdowns measured on Ryzen AI platforms.
- **Trade-offs:** `performance` costs more power/heat/noise/battery; power-saver can severely reduce inference speed; desktop policy may retake ownership.
- **Customise:** `sudo systemoptimiser apply linuxpower --linux-power performance`
- **Restore:** `sudo systemoptimiser reset linuxpower`.

</details>

<details>
<summary><strong>`thp` — transparent hugepage mode (experimental)</strong></summary>

- **What it does:** Sets kernel THP to `never`, application-opt-in `madvise`, or high-risk `always`; uses `defer+madvise` defrag outside `never`; applies immediately and persists through tmpfiles.
- **Benefit:** `never` may reduce fragmentation/allocation stalls; llama.cpp community measurements motivated application-level hugepage use.
- **Trade-offs:** Can regress bandwidth, increase allocation latency, fragmentation, or memory pressure; `always` is especially risky.
- **Customise:** `sudo systemoptimiser apply thp --thp-mode madvise`
- **Restore:** `sudo systemoptimiser reset thp` restores exact recorded enabled/defrag modes.

</details>

<details>
<summary><strong>`headless` / `services` — same optional access/idle-service choices as GB10</strong></summary>

- **What it does:** Boot without the desktop, and disable unused desktop/background services without purging packages.
- **Benefit:** The highest-confidence memory/idle-power levers on any Linux system.
- **Trade-offs:** Access-loss trade-offs are explicit; `headless` refuses machines without detected SSH recovery unless forced.
- **Customise:** Asked in guided setup; `--keep-desktop` opts out.
- **Restore:** `reset headless` / `reset services` (+ reboot for headless).

</details>

<details>
<summary><strong>`wifi` — NetworkManager power saving (explicit)</strong></summary>

- **What it does:** Configures NetworkManager Wi-Fi power saving when a NetworkManager Wi-Fi interface is present. Default `off` favours latency/throughput.
- **Benefit:** `--wifi-power on` saves idle power on battery-conscious systems.
- **Trade-offs:** Power saving can add latency or reduce throughput — never silently enabled in setup.
- **Customise:** `sudo systemoptimiser apply wifi --wifi-power on`
- **Restore:** `sudo systemoptimiser reset wifi` restores or removes the drop-in.

</details>

<details>
<summary><strong>`docker` — inference-ready Docker defaults (explicit)</strong></summary>

- **What it does:** Merges missing Docker defaults — NVIDIA runtime, bounded logs, high nofile, unlimited memlock — without overwriting existing daemon settings; restarts Docker when needed.
- **Benefit:** Containers inherit correct GPU runtime and memlock limits without manual daemon.json editing.
- **Trade-offs:** Restarting Docker disrupts running containers — explicit-only for that reason.
- **Customise:** `sudo systemoptimiser apply docker`
- **Restore:** `sudo systemoptimiser reset docker` restores or removes the recorded daemon.json.

</details>

<details>
<summary><strong>`kdump` — crashkernel memory reclaim (explicit)</strong></summary>

- **What it does:** Disables crashkernel/kdump after reboot.
- **Benefit:** Reclaims the reserved crash-dump memory — hundreds of MiB on typical configurations.
- **Trade-offs:** Kernel crash dumps are gone — an explicit memory-over-crash-diagnostics choice; reboot required both ways.
- **Customise:** `sudo systemoptimiser apply kdump`
- **Restore:** `sudo systemoptimiser reset kdump` + reboot.

</details>

<details>
<summary><strong>`protect` — critical-service weighting (explicit)</strong></summary>

- **What it does:** Protects the SSH listener, journald, and user slice with memory/CPU/IO weighting only — deliberately avoiding strong SSH OOM-score protection because SSH-launched workloads can inherit it.
- **Benefit:** Keeps remote access and logging responsive under memory pressure.
- **Trade-offs:** Weighting is soft protection, not a guarantee.
- **Customise:** `sudo systemoptimiser apply protect`
- **Restore:** `sudo systemoptimiser reset protect` removes the drop-ins; units are not restarted.

</details>


</details>


Read-only `doctor` diagnostics cover everything above plus PCIe Resizable BAR exposure, driver/kernel-module consistency, swappiness/zswap/zram memory policy, GPU NUMA topology, AMD/Intel topology safeguards, power-policy daemon conflicts, cgroup `dmem` device-memory registration, core-dump readiness, ConnectX-7 hotplug power state, and GB10 CPPC delivered-frequency samples — none of it mutates the machine.

</details>

## ↔️ Value presets and safe ranges

<details>
<summary><strong>↔️ Value presets and safe ranges — every tunable boundary</strong></summary>

TUI ←/→ presets:

| Setting | Presets | Recommended | Stock / maximum |
| --- | --- | --- | --- |
| CPU P-core cap | 2808 / 3000 / 3200 / 3400 / 3900 MHz / Uncapped | 3000 MHz | Uncapped |
| GPU clock cap | GB10: 1800–3003 MHz presets; PCIe: broader 1200–3000 MHz presets / Uncapped | 2200 MHz GB10 starting point | Uncapped |
| GPU power limit | 95 / 90 / 85 / 80 / 75 / 70 / 65 / 60% | user-selected after benchmarking | VBIOS/board default |
| AMD power cap | 95 / 90 / 85 / 80 / 75% / default | user-selected after benchmarking | factory default |
| Intel power cap | 95 / 90 / 80 / 70 / 60% / default | user-selected after benchmarking | rated sustained limit |
| THP mode | never / madvise / always | never or madvise only after benchmarking | kernel/platform default |
| AMD shared AI memory | 50 / 55 / 60 / 65 / 70 / 75 / 80% of RAM | 65% experimental starting point where headroom permits | kernel default, about half of RAM |
| Memory reserve | 256 / 512 / 1024 / 2048 / 4096 MiB | 512 MiB | 4096 MiB expert preset |
| OOM policy | backstop / ram-only | backstop | off unless `oom` is selected |
| Display memory | Auto / 0.5 / 1 / 2 / 4 GB | 0.5 GB headless / Auto desktop | Auto |
| Service reduction | basic / standard / extended | standard | basic |
| Linux power profile | power-saver / balanced / performance | hardware/workload-dependent | distribution/desktop default |
| Mac charger power mode | automatic / low / high | hardware/workload-dependent | automatic |
| AMD GPU performance level | auto / low / high | hardware/workload-dependent | auto |
| GB10 CPPC energy preference | 0 / 1 / 32 / 128 / 255 | 1 conservative experimental starting point | kernel/firmware default |

CLI safety bounds:

| Value | Accepted range |
| --- | --- |
| CPU | 1378–3900 MHz; below 2808 requires `--force`; or `uncapped` |
| GPU | GB10: 1800–3003 MHz; PCIe NVIDIA: 300–4000 MHz; or `uncapped` |
| Power limit | positive watts or 1–200% of the driver-reported board default, additionally bounded by each VBIOS-reported min/max |
| Intel power cap | positive watts or 50–100% of rated sustained limit; never above rated; `0` deliberately unsupported |
| THP mode | `never`, `madvise`, or `always` |
| GPU index | comma-separated detected NVIDIA GPU indices, or all |
| Memory floor | 128–4096 MiB |
| Watermark | 10–500 |
| Read-ahead | 128–32768 KiB |
| OOM TERM/KILL floors | 512–32768 MiB / 256 MiB to below TERM |
| Watchdog soft/hard floors | 2–64 GiB / 1 GiB to below soft |
| Firmware refresh time | HH:MM, or `vendor` |
| Display | `auto`, `0.5`, `1`, `2`, or `4` GB |
| CPPC energy preference | integer `0`–`255`, `performance`, `balanced`, or `efficiency` |

The highest MHz entries are still caps. `uncapped` is the true stock clock-ceiling removal; firmware, power, and thermal limits still apply.

For RTX power/clock experiments, benchmark one variable at a time. Start from the stock floating-clock baseline, use a representative model and context length, and compare tokens/s, TTFT/TPOT, watts, GPU/memory temperature, memory clock, and stability over a sustained run rather than a short burst. `nvidia-smi dmon -s pcu` is a useful vendor-documented monitoring loop. Measured RTX results are workload- and board-specific: batching and serving configuration often change energy per token far more than a power cap. A phase-aware H200/vLLM study also found that memory-bound decode may never reach the configured cap, so actual power draw matters more than the configured number.
 A detailed RTX 5090 measurement found the opposite trade-off for clock ceilings: they remove burst boost unconditionally and can cost much more decode speed than an equivalent power cap, so test power and clocks separately.

Memory-clock locking deserves special caution. The dramatic multi-GPU low-P-state evidence is primarily Windows/WDDM-specific; on Linux, treat `nvidia-smi -lmc` as a temporary diagnostic only when memory clocks remain low during active decode, benchmark it, then reset with `-rmc`. Do not persist it blindly because idle power can rise materially and support varies by GPU/driver.

<a id="restore-or-uncap"></a>

</details>

## ↩️ Restore or uncap

<details>
<summary><strong>↩️ Restore, undo, and uncap — exact rollback commands</strong></summary>

Fast clock restoration:

```bash
# Remove CPU/GPU caps and their persistent units.
sudo systemoptimiser apply cpu --cpu uncapped
sudo systemoptimiser apply gpu --gpu uncapped

# Restore the first values observed before systemoptimiser changed them.
sudo systemoptimiser reset cpu
sudo systemoptimiser reset gpu

# Remote rollback.
systemoptimiser reset cpu gpu --host user@spark
```

`uncapped` removes artificial clock ceilings. It does not change the CPU governor; use `reset cpu` to restore the recorded original frequency and governor values. Rollback is best-effort because packages installed by apt remain installed and firmware cannot be rolled back.

| Tweak | Restore command | Notes |
| --- | --- | --- |
| `time` | `sudo systemoptimiser reset time` | Restores chrony config and prior time-service state. |
| `storage` | `sudo systemoptimiser reset storage` | Restores the prior udev rule when one existed, otherwise removes the managed rule, and restores recorded read-ahead. |
| `cpu` | `sudo systemoptimiser reset cpu` | Restores recorded scaling min/max/governor values. |
| `gpu` | `sudo systemoptimiser reset gpu` | Restores each recorded locked GPU clock when one existed, otherwise unlocks it, and restores or removes persistent unit files according to the recorded originals. |
| `power` | `sudo systemoptimiser reset power` | Disables/removes the managed power-limit unit and restores first-observed per-GPU power limits where recorded. |
| `macgpu` | `sudo systemoptimiser reset macgpu` | Restores the first recorded Apple wired-memory ceiling. |
| `macpower` | `sudo systemoptimiser reset macpower` | Restores the recorded charger power mode. |
| `macheadless` | `sudo systemoptimiser reset macheadless` | Restores each recorded charger sleep, network-wake, and power-return `pmset` value. |
| `amdpower` | `sudo systemoptimiser reset amdpower` | Restores exact per-card AMD performance-level modes. |
| `amdpowercap` | `sudo systemoptimiser reset amdpowercap` | Restores exact per-card AMD microWatt power caps. |
| `amdmem` | `sudo systemoptimiser reset amdmem` | Restores the prior managed TTM configuration and regenerates initramfs where required; reboot required. |
| `linuxpower` | `sudo systemoptimiser reset linuxpower` | Restores the recorded power-profiles-daemon profile. |
| `intelpowercap` | `sudo systemoptimiser reset intelpowercap` | Restores exact positive per-device Intel xe microWatt power limits; disabled (`0`) protection limits are deliberately unsupported. |
| `memory` | `sudo systemoptimiser reset memory` | Restores or removes the recorded sysctl and watchdog files, then restores recorded values. |
| `thp` | `sudo systemoptimiser reset thp` | Restores recorded transparent-hugepage modes and removes or restores the tmpfiles rule. |
| `oom` | `sudo systemoptimiser reset oom` | Restores the prior earlyoom config/service state, watchdog kill-mode drop-in, and OOM-score drop-ins; package remains installed. |
| `display` | `sudo systemoptimiser reset display` | Requests the recorded display mode; reboot required. |
| `headless` | `sudo systemoptimiser reset headless` | Restores the prior default boot target; reboot required. |
| `services` | `sudo systemoptimiser reset services` | Re-enables/starts previously enabled/active services and restores the prior fwupd refresh schedule. |
| `docker` | `sudo systemoptimiser reset docker` | Restores or removes the recorded `/etc/docker/daemon.json`. |
| `wifi` | `sudo systemoptimiser reset wifi` | Restores or removes the NetworkManager power-save drop-in. |
| `persistence` | `sudo systemoptimiser reset persistence` | Restores the recorded `nvidia-persistenced` service state. |
| `kdump` | `sudo systemoptimiser reset kdump` | Restores GRUB/kdump service state; reboot required. |
| `protect` | `sudo systemoptimiser reset protect` | Removes managed SSH/journald/user-slice weighting drop-ins; units are not restarted. |
| `driver` | `sudo systemoptimiser reset driver` | Restores the prior coherent-memory module configuration and regenerates initramfs; reboot required. |
| `cppc` | `sudo systemoptimiser reset cppc` | Restores the prior CPPC module configuration and regenerates initramfs; reboot required. |
| `cppcepp` | `sudo systemoptimiser reset cppcepp` | Restores exact recorded per-CPU CPPC energy-preference values; reboot also resets this runtime-only setting. |

</details>

## 🧰 Common customisations

<details>
<summary><strong>🧰 Common customisations — copy-paste commands for frequent tweaks</strong></summary>

```bash
# Everything, but keep the graphical desktop and DGX Dashboard.
sudo systemoptimiser setup --keep-desktop --keep-dashboard

# Everything except memory watermarks and service disabling.
sudo systemoptimiser setup --skip memory,services

# GB10: lower-power GPU cap, custom model disk, and explicit CPU cap.
sudo systemoptimiser setup --gpu 2000 --cpu 3000 --disk nvme0n1

# PCIe RTX: inspect capability/link health, then try an explicit measured power experiment.
systemoptimiser doctor
sudo systemoptimiser apply power --power-limit 85% --gpu-index 0 --dry-run --yes
sudo systemoptimiser apply power --power-limit 85% --gpu-index 0 --yes
sudo systemoptimiser reset power

# PCIe RTX: set one GPU graphics-clock ceiling for benchmark consistency, then restore it.
sudo systemoptimiser apply gpu --gpu 1800 --gpu-index 0 --yes
sudo systemoptimiser reset gpu

# Move the daily firmware-metadata refresh to 07:30.
sudo systemoptimiser setup --firmware-refresh-time 07:30

# Apply or reapply only one thing.
sudo systemoptimiser apply cpu
sudo systemoptimiser apply gpu --gpu 2200

# Optional advanced hardening targets; each is reversible but none is in the default setup.
sudo systemoptimiser apply docker persistence wifi
# Explicit idle-power Wi-Fi trade-off: saves power but may add latency or reduce throughput.
sudo systemoptimiser apply wifi --wifi-power on
sudo systemoptimiser apply kdump     # explicit memory-over-crash-diagnostics choice; reboot required

# Optional memory-pressure guard. The default policy is the safer swap-aware backstop.
sudo systemoptimiser apply oom
sudo systemoptimiser apply oom --oom-term-mib 4096 --oom-kill-mib 2048 \
  --memguard-soft-gib 10 --memguard-hard-gib 4

# Expert RAM-only mode for GPU allocations that cannot swap. Read the caveats first.
sudo systemoptimiser apply oom --oom-policy ram-only \
  --oom-prefer 'my-inference-server|my-model-runner' \
  --oom-avoid 'systemd|sshd|dockerd|containerd|dbus|NetworkManager|pipewire|wireplumber'

# Inspect readiness without changing anything.
systemoptimiser doctor

# Optional GB10 experimental hardware workarounds; validate on your workload first.
sudo systemoptimiser apply driver --coherent-mode numa
sudo systemoptimiser apply cppc
# After autonomous CPPC is active, optionally test a runtime energy preference.
sudo systemoptimiser apply cppcepp --cppc-epp 128 --benchmark --benchmark-command 'your-inference-benchmark-command'
sudo systemoptimiser apply protect

# GB10: apply the same explicit plan to trusted SSH-discovered Sparks, one at a time.
sudo systemoptimiser apply cpu gpu memory storage --cluster --dry-run --yes
```

Service modes:

| Mode | Services disabled when installed |
| --- | --- |
| `basic` | Bluetooth, CUPS service/socket/path, cups-browsed, snapd core, and snap repair timer |
| `standard` | `basic` plus DGX Dashboard and dashboard-admin |
| `extended` | `standard` plus avahi, ModemManager, apport, and GNOME remote desktop |

`extended` intentionally avoids boot/storage/logging-critical services such as multipathd and rsyslog.

`fwupd-refresh.timer` is kept enabled so firmware metadata does not become stale. It is already a non-resident systemd timer: it starts a `Type=oneshot` refresh service, which exits after checking. The optimiser schedules that timer daily at 06:00 by default; use `--firmware-refresh-time HH:MM` to choose the local time or `--firmware-refresh-time vendor` to keep the distro schedule.

</details>

## 🔁 What needs a reboot?

<details>
<summary><strong>🔁 Which changes need a reboot</strong></summary>

- `display`: UEFI consumes the request and applies it at the next boot.
- `headless`: takes effect at the next boot.
- `kdump`: crashkernel memory already reserved by the current boot is reclaimed only after reboot.
- `driver` and `cppc`: module-option changes regenerate initramfs and require reboot.
- `protect`: weighting applies when the affected units/slices next start; the utility deliberately does not restart them.
- NetworkManager, systemd-resolved, journald, logind, dbus, and earlyoom OOM protection: takes effect when those services restart or at the next boot.
- firmware updates: follow the update instructions; usually reboot.

```bash
sudo reboot
systemoptimiser status
```

### If the desktop or network does not come back

The machine is usually recoverable without reinstalling:

1. Press **Ctrl+Alt+F2** and log in on the text console (or use SSH if it is still available).
2. Run `sudo systemoptimiser reset headless display` to restore the recorded boot/display settings.
3. Reboot, or run `sudo systemctl isolate graphical.target` after resetting headless to try the desktop immediately.
4. If rollback fails, copy the exact error before experimenting; `/var/lib/dgxgb10tweak/state.json` contains the recorded originals.
5. As a last resort for a one-off desktop boot, edit the kernel line in GRUB and append `systemd.unit=graphical.target`, then run the rollback after logging in.

</details>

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

`sudo systemoptimiser firmware` covers only the two `fwupdmgr` commands. Firmware is never part of `setup`, because OEM GB10 systems may use different channels and firmware rollback is outside this tool's scope.

</details>

<details>
<summary><strong>Cache cleaning</strong></summary>

Before loading a very large model:

```bash
sudo systemoptimiser clean
```

This performs `sync`, writes `3` to `drop_caches`, and requests memory compaction. It can stall the machine and is not a recurring timer.

</details>

Important caveats:

- Noninteractive `setup --yes` is server-oriented and includes `headless` plus service disabling. Guided setup now leaves both access/update-reducing choices off until you explicitly enable them. Use `--keep-desktop` or `--skip` for further control. PCIe RTX and GB10 plans are intentionally different.
- The 2200 MHz GPU default is the recommended GB10 balance of throughput, power, and heat. Choose 1800–2000 MHz for maximum efficiency when some prefill slowdown is acceptable, or higher/`uncapped` when compute throughput matters most. PCIe graphics clock ceilings are experimental and have no universal optimum.
- The 3000 MHz CPU default is the community P-core efficiency point. E-cores are deliberately not capped.
- The memory watchdog is intentionally non-lethal unless `oom` is explicitly applied. In dry-run mode it logs the victim it would choose. In kill mode it uses MemAvailable, the GB10-conservative KReclaimable adjustment, MemFree, PSI, allocation-rate projection, and swap-drain rate before acting; it first asks the kernel to reclaim file cache, then uses NVML per-process GPU memory where available with protected-process exclusions, SIGTERM before SIGKILL, cooldowns, and kill-rate limits.
- The watchdog compacts only when order-10 free blocks are scarce, more than 12 GiB is conservatively available, and at least five minutes have passed since the previous compaction. Compaction can still briefly stall the machine. earlyoom remains useful only as a backstop: its kernel `oom_score` victim selection can still be wrong for NVIDIA UMA allocations, especially in expert RAM-only mode.
- RTX power limits and graphics clock ceilings are experimental performance/efficiency changes, not guaranteed speed-ups. Measure tokens/s, watts, temperatures, and stability before keeping them; conflicting RTX 3090 measurements are precisely why no universal wattage is hard-coded.
- PCIe link generation can downshift at idle. Treat a lower current generation as a prompt to verify under load; width degradation is more consistently actionable.
- Docker hardening can restart Docker and interrupt running containers. Existing `/etc/docker/daemon.json` values win over the packaged defaults.
- `kdump` trades kernel crash diagnostics for memory headroom. It is explicit-only and never part of `setup`.
- Network status only diagnoses ConnectX-7 MTU and link state; it never changes MTU, netplan, subnets, or routes.
- Larger read-ahead helps sequential eager/no-mmap model loads. It does not fix mmap page-fault overhead.
- Do not purge the desktop as a substitute for headless boot; package dependency cascades can remove Spark platform packages.
- Firmware/OTA updates can re-enable disabled services; run `systemoptimiser status` after major updates.
- If a machine is already in the GB10 low-clock/EC latched state, the chrony tweak does not clear it. Shut down, remove AC power for one to five minutes, boot, then apply `time`.

## 🙏 Optimisation credits

<details>
<summary><strong>🙏 Optimisation credits — who discovered what</strong></summary>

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
| Diagnostics, firmware/fan guards, CPPC/coherent-memory research | malvavisc0 | [PR #25 research and implementation](https://github.com/0xWhiteMage/DGX-Spark-GB10-SystemOptimiser/pull/25) |
| Cross-Spark detection/sync idea | javierbits | [issue #26](https://github.com/0xWhiteMage/DGX-Spark-GB10-SystemOptimiser/issues/26) |
| Fragmentation compaction watchdog | MiaAI Lab community incident analysis | [DeepSeek multi-node fragmentation issue](https://github.com/MiaAI-Lab/DeepSeek-v4.1-Flash-DGX-Sparks/issues/23) |
| Docker runtime, log, and ulimit hardening | eous · Techno Tim ([@TechnoTimLive](https://x.com/TechnoTimLive)) | [dgx-spark-tune](https://github.com/eous/dgx-spark-tune) · [Ubuntu Server on DGX Spark](https://technotim.com/posts/ubuntu-gb10/) |
| Wi-Fi power-save disable and NVIDIA persistence mode | eous | [dgx-spark-tune](https://github.com/eous/dgx-spark-tune) |
| kdump/crashkernel memory reclaim option | Marcin Junczys-Dowmunt | [Recovering 4.1 GiB of RAM on NVIDIA DGX Spark](https://www.junczys.net/blog/recovering-4-1-gib-dgx-spark/) |
| ConnectX-7 network diagnostics | sparkrun · kernelsparks · Kdurazzo | [sparkrun networking guide](https://sparkrun.dev/getting-started/networking/) · [cluster ports, cables, and topologies](https://kernelsparks.com/posts/dgx-spark-cluster-ports-cables-topologies/) · [dual-Spark cluster guide](https://github.com/Kdurazzo/dual-dgx-spark-config-guide) |
| Display memory reservation | NVIDIA documentation · al-engr production operators | [DGX Spark UEFI settings](https://docs.nvidia.com/dgx/dgx-spark/uefi-settings.html) · [DGX Spark — How We Run Them](https://al-engr.com/dgx-spark-how-we-run-them.html) |
| NVMe read-ahead 8192 | sumitg, NVIDIA forum | [Slow mmap/model-loading thread, post 11](https://forums.developer.nvidia.com/t/very-slow-mmap-on-dgx-spark-that-affects-model-loading-questions-to-nvidia/349886/11) |
| Headless boot and idle-service reduction | jetspark · Techno Tim ([@TechnoTimLive](https://x.com/TechnoTimLive)) · Sggin1 | [Let's optimize DGX Spark](https://forums.developer.nvidia.com/t/lets-optimize-dgx-spark/387929) · [Ubuntu Server on DGX Spark](https://technotim.com/posts/ubuntu-gb10/) · [Memory creep on DGX Spark](https://forums.developer.nvidia.com/t/memory-creep-on-dgx-spark-where-your-128-gb-actually-goes-and-how-to-stop-it/364886) |
| Clean memory: cache drop and compaction | Christopher Owen ([@christopherowen](https://x.com/christopherowen)) | [spark-ds41f](https://github.com/christopherowen/spark-ds41f) |
| Firmware metadata refresh scheduling | Peter Morris ([@MrPeterLMorris](https://x.com/MrPeterLMorris)) | Community scheduling feedback |
| RTX/local-AI evidence model and non-automation policy | NVIDIA documentation plus measured community studies | [v0.4 evidence matrix](docs/v0.4-local-ai-evidence.md) |
| Firmware update path | NVIDIA | [OS and Component Update Guide](https://docs.nvidia.com/dgx/dgx-spark/os-and-component-update.html) · [DGX Spark release notes](https://docs.nvidia.com/dgx/dgx-spark/release-notes.html) |

† The `trevtravtrev` X account appears likely to belong to the sparktuner author, but that attribution is not confirmed, so only the GitHub source is linked.

<a id="release-notes"></a>

</details>

## 📝 Release notes

| Release | Status | Notes |
| --- | --- | --- |
| v0.4 | Stable release on `main` | Generic local-AI positioning, `systemoptimiser` naming, RTX 20/30/40/50 capability detection, PCIe power/clock experiments, multi-GPU rollback, hardware-adaptive plans, cross-platform memory/idle-power guidance, benchmark evidence, and evidence-matrix documentation. See the [v0.4.0 release](https://github.com/0xWhiteMage/DGX-Spark-GB10-SystemOptimiser/releases/tag/v0.4.0). |
| v0.3 | Previous stable release | Adaptive preflight detection, UMA-aware memory guarding, cross-Spark sync, friction-reduced TUI review/apply flow, `doctor`, hardware guards, and opt-in driver/CPPC/protect targets. See the [v0.3.0 release](https://github.com/0xWhiteMage/DGX-Spark-GB10-SystemOptimiser/releases/tag/v0.3.0). |
| v0.2 | Earlier stable release | Guided TUI, reversible tuning, SSH targets, update checks, rollback hardening, firmware scheduling, and polished documentation. See [CHANGELOG.md](CHANGELOG.md#020---2026-12-10). |
| v0.1 | Initial release | Dependency-free CLI baseline for clock, memory, display, storage, service, and firmware tuning. See [CHANGELOG.md](CHANGELOG.md#010---2026-12-09). |

The changelog follows the [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) structure. v0.4.0 is the current stable release on `main`; physical-hardware validation gaps remain documented in [CHANGELOG.md](CHANGELOG.md#040---2026-12-19).

## 🧪 Development

```bash
python3 -m py_compile sparktuner
python3 -m unittest discover -s tests -v
./systemoptimiser setup --dry-run --yes --allow-non-gb10
```

Evidence, measurements, exclusions, and source links: [GB10 research](docs/research.md) and the [v0.4 local-AI evidence matrix](docs/v0.4-local-ai-evidence.md).

## 🧬 Validate on your hardware

The most valuable contribution this project accepts is **measured evidence from real hardware**. Experimental targets are validation-limited by design — if you own a GB10, RTX, AMD Radeon/Ryzen, Intel-graphics, or Apple Silicon system, your measurements decide what gets promoted:

1. Run the target with `systemoptimiser bench` before and after (memory bandwidth plus `--benchmark-command` for real tokens-per-second).
2. Verify `reset` restores exact original values.
3. Open a [hardware validation report](../../issues/new?template=hardware-validation.md) with the evidence — contradicting results are just as welcome as confirmations.

Promotion follows a fixed ladder — experimental → recommended opt-in → default-on — documented in [CONTRIBUTING.md](CONTRIBUTING.md#hardware-validation-and-the-promotion-pathway). Targets only become default-on when the downside is bounded at zero for users who never touch the workload. This project tunes the OS and hardware only; engine-level tuning (llama.cpp, Ollama, vLLM, MLX, ROCm internals) stays out of scope.

---

<div align="center">
<strong>Local AI System Optimiser</strong> · <a href="https://x.com/0xWhiteMage">@0xWhiteMage</a> · <a href="https://kearugalabs.com">Kearuga Labs</a> · <a href="mailto:mage@kearugalabs.com">mage@kearugalabs.com</a><br>
Community tooling, not an NVIDIA-supported product.
</div>
