# Changelog

All notable changes to Local AI System Optimiser (formerly DGX Spark / GB10 System Optimiser) are documented here.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project intends to follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html). Dates use UTC.

## [0.4.0] - 2026-12-19

> **Status:** stable v0.4 release on `main`; builds report `v0.4`. v0.4.0 contains the generic local-AI/RTX generalisation on top of the released v0.3 GB10 work. Physical GB10, RTX, AMD, and Apple Silicon validation remains limited as documented in the detailed notes below.

### Added

#### v0.4 local-AI generalisation

- **Launch-audit correctness hardening**: `memory`, `memmap`, and `storage` now refuse to overwrite pre-existing user-owned sysctl/udev configuration (matching the refusal long enforced by module configuration, fwupd drop-ins, Docker `daemon.json`, `amdmem`, and `macgpu`); `memmap` never pins a ceiling below a deliberately raised existing value, no longer disturbs memory-watchdog ownership in apply ordering or undo cleanup, and undoing it where never applied is a no-op rather than an error. `doctor` now reports the current `vm.max_map_count` with the zero-cost raise opportunity and whether the macgpu boot-persistence LaunchDaemon is installed.
- **Hardware-validation promotion pathway**: CONTRIBUTING.md documents the fixed three-tier ladder (experimental → recommended opt-in → default-on) with exact evidence requirements for validation pull requests — hardware/software inventory, exact commands, repeated before/after `bench` measurements, rollback verification, and scope statements. A hardware-validation issue template makes submitting measured evidence (including contradicting results) a first-class contribution, and the README invites community validation prominently.
- **Apple GPU wired-memory ceiling promotion and boot persistence**: `macgpu` is promoted from experimental to a Recommended explicit opt-in target on Apple Silicon — Apple's own MLX documentation documents the sysctl, independent reproduction is broad, the downside is user-chosen with headroom validation, and rollback is exact. Applies immediately and now persists across reboots through a managed RunAtLoad LaunchDaemon (`/Library/LaunchDaemons/com.systemoptimiser.macgpu-wired-limit.plist`); `default` removes the persistence, rollback restores the exact recorded value and removes or restores the plist, and a user-owned plist at that path is never overwritten. It is never automatic because the ceiling trades memory against macOS/applications when actually used. `doctor` additionally warns when Metal debug/validation environment variables are exported and explains the jetsam/kernel-panic caveat of GPU-wired memory.
- **Upstream-endorsed memory-map ceiling raise** through `memmap`: raises `vm.max_map_count` to 1048576 (the default upstream Linux adopted after the Valve/kernel-mm discussion; vLLM-class serving hits the older 65530 ceiling still shipped by LTS kernels). Default-on Recommended on GB10, PCIe NVIDIA, and generic Linux — the ceiling allocates nothing, systems already above it are left unchanged, applies immediately plus persists `/etc/sysctl.d/99-systemoptimiser-memmap.conf`, and rollback restores the exact recorded value. Refused on macOS where the sysctl does not exist.
- **Running-engine detection and API measurement**: read-only detection of inference engines serving right now on their default ports (Ollama 11434, llama.cpp server 8080, LM Studio 1234, vLLM 8000), preferred over merely-installed harnesses in both the guided picker and `--benchmark-harness auto`. Where the engine reports server-side tokens/s (Ollama `eval_count`/`eval_duration`, llama.cpp `timings.predicted_per_second`) the measurement runs through the engine's own API with no external timing noise; engines that do not report it get honest guidance instead of fake precision. Agent harnesses that route to backends rather than serve inference are deliberately not measured through: that would time their agent loop, not decode.
- **Inference-harness detection for measurement**: read-only detection of installed Ollama (including its local model list), llama.cpp, vLLM, and MLX harnesses. The guided TUI `B` flow now offers the detected harnesses, constructs the measurement command for review and editing (Ollama fully automatic from its installed models; other harnesses prefill a template needing the user's model), and then offers the auto-rollback threshold — the whole measure-and-decide loop is one seamless guided path. `--benchmark-harness auto|ollama|llama.cpp|vllm|mlx` does the same non-interactively, refusing with a clear template hint when a harness needs information only the user has. Detection never downloads models, never starts servers, and never tunes the harness — engines remain untouched; only the OS and hardware underneath them are tuned.
- **Automatic rollback of unproven changes**: `setup`/`apply --rollback-unproven PCT` measures each target as before and, when tokens/s regresses beyond the given threshold versus before that target applied, immediately reverts just that target through the normal rollback path before the next target applies — the evidence entry records the automatic decision, SSH targets are never rolled back automatically (manual review is printed instead), and a failed automatic rollback never breaks the apply run.
- **Harness-agnostic benchmark evidence workflow**:
  - new `systemoptimiser bench` command runs a lightweight memory-copy benchmark while sampling available temperature, fan, memory-headroom, and NVIDIA/AMD GPU power/utilisation/clock/memory telemetry;
  - optional `--benchmark-command` wraps the user's own inference benchmark without choosing llama.cpp/Ollama/vLLM/MLX/ROCm for them, parsing explicit `tokens_per_second`/JSON/bare-number output;
  - `setup`/`apply --benchmark` can measure immediately before and after each target, print per-target deltas, mark reboot-dependent targets honestly, and save the latest evidence for read-only `doctor` review; the guided TUI exposes the same workflow through `B` with exact command review before apply;
  - only a hash of the user command is persisted, completed target evidence is saved incrementally across interruptions, and the interface warns that sequential measurements are noisy evidence rather than independent proof of causation.
- **Local AI System Optimiser positioning** with `systemoptimiser` as the primary installed command; `aituner`, `sparktuner`, `sparktweak`, and `dgxgb10tweak` remain compatibility aliases.
- **NVIDIA GPU inventory and capability classification** for GB10 and PCIe NVIDIA systems:
  - GPU name, RTX 20/30/40/50 or GB10 family, compute capability, driver version, CUDA driver API, VRAM use, power constraints, maximum clocks, optional memory clocks/temperature, Resizable BAR state, and PCIe current/maximum generation/width where exposed by the driver;
  - robust fallback query sets for older `nvidia-smi` implementations;
  - kernel PCI `resourceN_resize`/`resource` diagnostics for Resizable BAR capability and allocated memory-BAR coverage, plus NVIDIA kernel-module/userspace driver-version mismatch warnings;
  - AI datatype guidance for Turing, Ampere, Ada, consumer Blackwell, and GB10, including the R570/CUDA 12.8 Blackwell baseline warning.
- **Hardware-adaptive platform plans**:
  - PCIe NVIDIA systems default to `storage`, `persistence`, `headless`, and `services`;
  - GB10/UMA-only targets (`time`, `cpu`, `memory`, `oom`, `display`, `firmware`, `driver`, and `cppc`) are refused on PCIe RTX systems instead of being misapplied;
  - `power` is refused on GB10 because GB10 clock tuning remains the validated path.
- **Experimental PCIe GPU power limiting** through `power`:
  - watts or percentage-of-board-default input, with TUI presets extended into the measured 60–65% efficiency-knee region while retaining VBIOS validation;
  - pre-apply validation against each GPU's reported VBIOS minimum/maximum, refusing cards that do not report those constraints;
  - optional `--gpu-index` targeting;
  - immediate per-GPU application plus a persistent systemd unit;
  - first-observed per-GPU rollback, including values captured across separate subset applications.
- **Multi-GPU clock targeting and rollback**:
  - PCIe graphics clock ceilings remain explicit experimental rather than a stable recommendation;
  - `--gpu-index` can select one or more GPUs;
  - per-GPU locked-clock originals are recorded and restored independently; driver-reported maximum clocks are validated where inventory exposes them.
- **PCIe AI guidance in `doctor`**, covering persistence, measured/conflicting clock and power evidence, datatype capability, memory temperature/clock behaviour, NUMA/application placement, batching, KV-cache/flash-attention, speculative-decoding, multi-GPU topology/split mode, memory-clock/P-state diagnosis, kernel-stability warnings, and MoE offload considerations, PCIe link degradation, platform-dependent power support, unexpected power-cap/thermal symptoms, live power-draw-versus-cap engagement, zero-fan/high-power suspicion, swappiness/swap/zswap/zram memory-policy state, multi-node GPU NUMA topology, and techniques deliberately not automated.
- **PCIe link findings** in `doctor` when current width or generation is below the maximum reported by the driver, with model-load/offload context.
- **Remote and multi-host RTX awareness**:
  - manual `--host`/`--hosts` targets can be PCIe NVIDIA machines as well as GB10 systems, with remote platform detection driving the default plan and TUI choices;
  - automatic discovery is limited to positively identified local-AI platforms and excludes unknown/generic Linux machines; manual hosts may still be generic where the selected targets are compatible;
  - mixed GB10/PCIe batches are refused for platform-specific plans and limited to clearly generic targets.
- **GB10 CPPC feedback diagnostics** using kernel-documented `acpi_cppc` reference/delivered counters, with an explicit warning that idle samples are low and users should run `doctor` during inference.
- **Generic Linux device-memory/forensics diagnostics** for cgroup `dmem` registration and core-dump readiness, using Linux kernel documentation plus blackbox/gpu-oom-guard unified-memory incident evidence. No driver patching, core-dump installation, or hardware-watchdog mutation is automated.
- **Memory-opportunity diagnostics in `doctor`**: Linux output now measures optional managed-service memory, graphical startup state, crashkernel reservation, and GB10 display reservation before users trade access or crash diagnostics for memory; Apple output reports compressed memory and explicitly states that `macheadless` saves no memory. Evidence documentation now explains why macOS memory compression/caches, zram/zswap/swappiness, and Windows memory-compression/WDDM shared-memory behaviour are not safe universal mutation targets.
- **Idle-power and energy evidence**:
  - `doctor` now separates safe memory/idle-power opportunities, NetworkManager Wi-Fi power-saving state, NVIDIA persistence idle-cost trade-offs, Linux power-profile implications, and GB10 CPPC energy-preference availability;
  - GB10 ConnectX-7 hotplug support is reported read-only, including NVIDIA's up-to-18 W uncabled-adapter evidence and the explicit limit that there is no supported cabled-adapter disable;
  - `wifi` can now explicitly enable NetworkManager power saving with `--wifi-power on` while preserving the latency-oriented legacy `off` default and exact managed-file rollback;
  - experimental GB10 `cppcepp` writes bounded 0–255 autonomous-CPPC energy preferences only when the kernel exposes active autonomous CPPC plus readable per-CPU controls, records exact per-CPU values, and remains runtime-only/experimental because independent idle-power measurements are limited;
  - Mac/Linux/AMD experimental power descriptions are now value-aware so low-power choices are described as energy savers and performance choices as energy costs, while powertop auto-tune, PCIe ASPM/boot flags, USB autosuspend, disk spindown, fan control, and cabled ConnectX removal remain non-automated.
- **Evidence matrix** at `docs/v0.4-local-ai-evidence.md`, separating vendor-documented mechanisms, measured community evidence, weak evidence, advisory-only decisions, and techniques that must not be automated.
- **UX and machine-safety hardening from a seven-specialist review swarm**:
  - every CLI, fallback-wizard, TUI, and cluster review now shares the same target-specific warning generator, including persistence, reboot, service/update, recovery-access, rollback, experimental, host-key, and remote-payload consequences;
  - final TUI review is scrollable, no longer ellipsizes the exact host/target list, and keeps access/update/reboot warnings ahead of lower-priority experiment text;
  - review lines now name the persistent file/systemd/UEFI/boot effect for each selected target instead of only saying that a tweak will be applied;
  - TUI completion/failure leaves durable terminal output after curses exits, including verification, reboot, and rollback guidance;
  - headless boot, service reduction, and DGX Dashboard disabling are explicit guided opt-ins rather than pre-enabled choices; noninteractive `--yes` remains the explicit server-oriented automation path;
  - headless apply refuses machines with no detected SSH recovery unless `--force` is explicit, refuses a hot zero-RPM fan state without force, and prints Ctrl+Alt+F2/reset recovery guidance;
  - the plain wizard asks headless before display memory so an implicit desktop plan returns to Auto instead of silently retaining the 0.5 GB text-console reservation;
  - package installation no longer writes a global `/usr/sbin/policy-rc.d` guard that could survive a crash and affect unrelated future upgrades;
  - firmware update command now warns and requires confirmation or `--yes` at its own irreversible entry point;
  - undo explains baseline-restoration semantics, consolidates reboot-pending rollback targets, reminds users that firmware is permanent, and warns that discarding corrupt state destroys rollback originals;
  - PCIe power/clock experiments explicitly disclose boot persistence, above-default NVIDIA power requires `--force`, and persistent units and newly recorded power/clock rollback originals use GPU UUID/PCI selectors where available rather than unstable numeric indices;
  - PCIe clock copy now correctly says graphics clock ceiling rather than fixed clock lock;
  - `amdpower` requires positive integrated-memory topology without force, `amdmem` requires established RDNA3.5 kernel support without force, and AMD temperature reporting enumerates labelled sensors;
  - first-use documentation now follows the inspect → dry-run → interactive-apply sequence, uses the v0.4 branch explicitly, and includes a desktop/headless recovery card.
- **Apple Silicon macOS support**:
  - ARM64 macOS platform detection through local hardware inventory and remote SSH probing;
  - macOS-aware install/state paths (`/usr/local/bin` and `/var/db/systemoptimiser` on macOS);
  - read-only unified-memory, wired-limit, charger-power, headless `pmset` sleep/network-wake/power-return capability, Low Power Mode, and swap-pressure status/doctor/preflight reporting;
  - optional `macheadless` for Mac Studio, Mac mini, and similar always-on Apple Silicon machines: vendor `pmset` charger sleep prevention, network wake where supported, and legacy power-loss or newer always-on-power-connect return where supported, with battery policy unchanged and exact-value rollback. It deliberately does not claim a true GUI-free macOS mode or enable SSH/Remote Login;
  - explicit `macgpu` applying `iogpu.wired_limit_mb` immediately with headroom validation and first-value rollback (initially experimental without persistence; since promoted to a Recommended opt-in with managed boot persistence — see the promotion entry above);
  - explicit experimental `macpower` applying charger-only `pmset -c powermode` with battery policy unchanged, Low/High Power capability refusal when `pmset -g cap` is available, and first-value rollback;
  - Apple-only target gating so Linux/GB10/NVIDIA mutations cannot be applied to macOS.
- **Generic Linux, AMD Radeon/Ryzen, and Omarchy/Arch support**:
  - non-NVIDIA Linux is now a distinct `linux-generic` platform rather than falling through to GB10 defaults;
  - generic Linux receives only `storage` as a stable default, with inappropriate GB10/NVIDIA targets refused;
  - `doctor` reports distribution, CPU governors/energy preferences, power-profiles-daemon, ACPI platform profile, ROCm presence, AMD DRM inventory, VRAM/GTT use, power draw/cap, temperature, PCIe link state, TTM shared-memory state, and measurement guidance;
  - Omarchy is detected and users are directed to native `omarchy powerprofiles set ac performance` rather than having the optimiser fight power-profiles-daemon ownership;
  - read-only RDNA3.5 kernel-support, Linux 7.4 PerfOpt, IOMMU boot-mode, deprecated `amdgpu.gttsize`, TTM `pages_limit`, and permanently reserved `ttm.page_pool_size` diagnostics;
  - explicit experimental `amdpower` writes AMD `power_dpm_force_performance_level` only when the sysfs interface exists, supports `--amd-device` selection, records original per-device values, and rolls them back;
  - explicit experimental `amdpowercap` writes AMD `power1_cap` within driver/vBIOS-reported bounds, accepts watts/percent/minimum/default, refuses cards without verifiable factory/current caps, refuses increases above factory default, supports `--amd-device` selection, records exact microWatt originals, and rolls them back;
  - explicit experimental `amdmem` writes managed `/etc/modprobe.d/ttm.conf` TTM/GTT shared-memory configuration for unified-memory Ryzen/RDNA3.5 systems, validates RAM headroom and percentage bounds, refuses user-owned TTM configuration, regenerates initramfs only when TTM is present or conservatively when unknown, and rolls back the prior configuration with reboot required. It now uses amdgpu `vddnb` as positive APU evidence and refuses mixed discrete/integrated or unreported AMD display topologies because TTM `pages_limit` is global;
  - AMD guidance now separates reproducible RX 7900 XTX power-cap evidence, AMD RDNA3.5 shared-memory documentation, Strix Point performance-level evidence, runtime-owned ROCm/HIP/Vulkan/speculative-decoding choices, and explicitly non-automated undervolt/OverDrive/fan/unlock/BIOS mechanisms;
  - explicit experimental `linuxpower` sets power-profiles-daemon on non-Omarchy Linux, records/restores the first profile, is refused on Omarchy so native per-source ownership is preserved, and is refused when active TuneD, auto-cpufreq, or TLP services already own power policy;
  - active LACT ownership is detected and warned about before AMD power/cap writes because the daemon can reapply or reset GPU settings;
  - Intel graphics receives PCI/xe/i915 inventory, PCIe link, kernel ReBAR sysfs, and xe hwmon power-limit diagnostics; explicit experimental `intelpowercap` writes positive xe `power1_max` values within `power1_rated_max`, deliberately refuses `0` because that disables protection, supports PCI targeting, warns when hardware clamps the value, and rolls back exact microWatt originals. xe/i915 force-probe flags, firmware changes, fan control, and runtime selection remain non-automated;
  - remote SSH probes report Apple Silicon, AMD GPU/power-level/power-cap/TTM/unified-memory topology, Intel xe power-cap interface, NVIDIA power/clock mutation capability, wired-memory-sysctl, pmset headless capabilities, Omarchy, and power-profiles-daemon capability so mixed manual host batches are green-lit per target before any mutation.
  - audit-hardened driver/CPPC initramfs regeneration now uses the available distribution tool (`update-initramfs`, `dracut`, or `mkinitcpio`), older NVIDIA drivers retain UUID inventory when PCI bus queries are unsupported, unlocked `N/A` clock state rolls back through driver reset rather than aborting apply, cluster green-lights reject GB10 clock requests outside the validated range, interrupted benchmark evidence is marked on Ctrl+C, concurrent apply/rollback fails fast with a clear lock error, and empty SSH/skip option values are rejected instead of being silently ignored, runtime-enabled service rollback is exact, deleted GRUB snippets can still be restored, benchmark evidence avoids raw commands and is readable for unprivileged doctor review, memory-pressure telemetry covers the benchmark allocation, finite benchmark throughput is enforced, manual/discovered cluster hosts combine without unfrozen rediscovery, chrony snippet rollback is pre-planned atomically, non-TTY SSH probes use process-group-aware timeouts, Docker hardening is NVIDIA-gated and daemon-aware, and strict CPU validation requires a detected GB10 P-core policy.
  - Further audit hardening canonicalises modern eight-digit NVIDIA PCI domains, vendor-gates remote AMD power-cap probing, rejects nonprintable OOM regexes, tolerates shell startup noise in SSH probe/copy markers, verifies headless SSH recovery during strict validation, escalates timed-out benchmark/SSH/process groups to SIGKILL when grandchildren ignore SIGTERM, avoids duplicate remote rollback after successful recovery, preserves stable per-GPU UUID entries for temporarily absent cards, and makes firmware-refresh/service application idempotent enough to report truthful no-op benchmark evidence.
  - Post-U405 audit hardening makes rollback capture use one opened file descriptor, records empty extended-attribute sets distinctly from unknown legacy metadata, reports incomplete metadata restoration, restores active masked services correctly, canonicalises PCI selectors through GPU rollback and persistent-unit migration, preserves legacy undo reach, sizes remote apply/undo timeouts for package and initramfs recovery paths, corrects sudo SSH user context and OpenSSH known-hosts option encoding, validates broken/custom fwupd drop-ins consistently, keeps Intel unbound GPUs truthful, and stops same-process-group benchmark background children before they can contaminate following measurements.
  - Latest audit hardening initialises remote interruption rollback bookkeeping before SSH cleanup can begin, uses neutral remote timeout wording for apply/undo streaming, preserves unknown legacy xattrs without treating newly created files as metadata failures, avoids copying regular-file xattrs onto restored symlinks, keeps generic memory-policy guidance visible without cgroup `dmem`, and remeasures benchmark baselines after delayed targets.
  - Continued audit hardening validates interrupted rollback journal/service metadata before use, prevents raw-PID fallback from hitting recycled processes, cleans up isolated SSH process groups on interruption as well as timeout, refuses hard-linked managed files whose shared identity cannot be rolled back safely, avoids false installer provenance inherited from parent Git checkouts, preserves SSH-configured ports for bracketed targets without explicit ports, deduplicates experimental-target classification, and uses the real system page size consistently for AMD shared-memory validation.
  - SSH/rollback follow-up hardening kills streaming SSH process groups when sudo-password stdin handling is interrupted, lets sudo-demoted key/agent SSH use the invoking user's normal SSH configuration instead of clobbering custom known-hosts settings, and closes the remaining raw-PID fallback race in timed command cleanup.
  - State/evidence hardening now refuses symlinked or group/world-writable rollback state directories before root state mutations and preserves per-target benchmark before-measurement errors/warnings so failed baselines are visible instead of looking like ordinary unavailable deltas.
  - Update-trust hardening now prevents root-run checkout/installer provenance Git commands from executing repository-controlled configuration across account boundaries, skips unsafe installer provenance instead, and isolates the official `main` revision lookup from ambient Git URL/ssh/credential/repository/execution overrides.
  - Latest hardening preserves valid continued and multiline-quoted GRUB assignments while removing active crashkernel entries, scans the documented `/usr/local/lib/modprobe.d` precedence directory, probes newer initramfs images instead of only the running kernel's image, corrects the released v0.3/current-main documentation, removes an invalid reset example, aligns OOM regex validation/watchdog matching with POSIX newline, end-anchor, and brace-interval semantics shared with earlyoom, matches watchdog victim regexes against comm/cmdline without corrupting anchors, clears empty interrupted-apply journals left by baseline cancellation, isolates official Git operations from repository/TLS environment overrides, accepts POSIX-compatible empty-upper regex intervals, regenerates initramfs for all installed kernels, validates persistent NVIDIA unit executable paths, and tolerates non-UTF-8 process names in the memory watchdog.
  - Audit follow-up makes unprivileged repeat dry runs recognise root-owned managed files correctly, fixes the GPU uncapped selector lookup crash, and resets clocks when the driver cannot prove they are already unlocked rather than treating unknown state as uncapped.
  - Installer/headless audit follow-up stops provenance-inspection mode from creating the state directory unnecessarily and no longer treats runtime-only SSH enablement as reboot-persistent headless recovery.
  - Update hardening fast-forwards a checkout only to the exact reviewed GitHub-main revision rather than a raced newer `FETCH_HEAD`.
  - Persistent GPU unit migration now canonicalises numeric, PCI-bus, and UUID aliases for the same GPU, avoiding duplicate conflicting boot-time clock or power commands.
  - Persistent GPU unit generation now rejects existing `nvidia-smi` executable paths that are not root-owned and non-writable before embedding them in boot-time systemd commands.
  - CPU applies now refuse incomplete cpufreq policy captures because the generated helper could otherwise tune a policy whose original frequency or governor was never recorded.
  - Built-in memory-copy benchmark throughput now uses the exact copied byte count instead of inflating results by the buffer size in MiB.
  - Memory-watchdog regex fallback protection now preserves the full managed critical-service list if a custom protection regex cannot be compiled.
  - Headless SSH recovery detection no longer treats a merely static SSH socket as persistent boot recovery.

- **Adaptive preflight detection** before local and remote apply:
  - OS, kernel, DGX release where present, NVIDIA driver, and firmware versions where exposed through fwupd;
  - passive ConnectX-7 fabric classification as `standalone-or-unlinked`, `switchless-likely`, `switchless-possible`, `switched-likely`, `unknown`, or `no-connectx`;
  - display EFI-variable capability, fan-controller/daemon state, and CPPC `auto_sel_mode` capability.
- **`systemoptimiser doctor`**: read-only diagnostics for GPU throttle symptoms, the USB-PD low-clock latch pattern, firmware/fan state, CPPC state, conservative memory headroom, competing OOM daemons, display support, and direct-fabric MTU warnings.
- **`systemoptimiser cluster`**: local fabric topology summary plus discovery of trusted GB10 peers already present in SSH config/known_hosts.
- **One-shot multi-Spark apply** through `apply --cluster` or `--hosts`:
  - applies the same explicit target plan to discovered trusted peers and/or comma-separated manual hosts one at a time;
  - can include the local Spark first through `--include-local`; the TUI does this automatically on a GB10 controller;
  - probes and green-lights every host before any mutation, including passwordless sudo where noninteractive application requires it;
  - copies only a temporary remote payload and removes it afterwards;
  - uses existing key/agent trust and strict host-key checking for discovered, manual, relay, and mutation paths; users verify a new host once through normal OpenSSH before use;
  - supports `--ssh-via`/`--via` OpenSSH ProxyJump relay mode when peers are reachable through one bastion Spark;
  - requires interactive confirmation or `--yes`;
  - freezes the reviewed TUI host set for apply, stops after the first host failure, and rolls back previously completed hosts best-effort in reverse order.
- **Low-friction cluster TUI controls**: `c` toggles trusted cluster mode, `i` accepts comma-separated host/IP lists, `L` controls local-machine inclusion, and `v` configures an optional SSH relay.
- **Evidence-labelled experimental optimisation menu**:
  - stable recommendations remain separate from experiments in the TUI and fallback wizard;
  - experiments are off by default, progressively disclosed, and require an explicit acknowledgement before entering final review;
  - each experiment states evidence maturity, benefit, trade-off, risk, and rollback expectations;
  - final review repeats the exact experimental targets before mutation.
- **Experimental `thp` target**: transparent-hugepage `never` mode remains the conservative default, while explicit `madvise` and high-risk `always` modes can now be tested through `--thp-mode`; the implementation uses `defer+madvise` defrag outside `never`, applies immediately, persists through tmpfiles, restores exact original enabled/defrag modes, and warns that evidence is workload-dependent.
- **Friction-reduced guided setup UX**:
  - bare `systemoptimiser` opens the same guided setup as `systemoptimiser setup`;
  - trusted SSH peer discovery runs in the background instead of blocking menu startup;
  - invalid/empty target and discovery states produce visible notices;
  - Enter opens a final review of exact target(s), tuned values, device selectors, selected steps, and safety warnings instead of applying immediately;
  - the apply screen identifies the current cluster host and explains Ctrl+C stop/rollback behaviour;
  - platform-specific baselines are honest when only automatic storage or no stable step exists, and narrow-terminal branding/rules adapt instead of wrapping awkwardly;
  - recommendation profiles are now explicit for every detected setup: filled markers identify default-on recommendations, hollow markers identify optional access/convenience trade-offs, stable rows explain their class and evidence boundary, generic Linux exposes headless/service reduction only as default-off optional choices, PCIe persistence is recommended only when the daemon unit is detected, and the final review/CLI plan repeats the platform profile;
  - compact terminals now use the empty/full-width detail area instead of truncating every effect and trade-off into the narrow recommendation column, fallback prompts show the correct post-target baseline/profile rather than the controller's pre-target guess, guided display memory starts at desktop Auto until headless is chosen, and experimental values are labelled as starting points;
  - `?` opens in-TUI key help;
  - fallback prompts and the final plain-text review show exact manual cluster hosts;
  - local root requirements are detected before users spend time answering the full fallback questionnaire.
- **sudo-aware SSH trust**: when launched through sudo, cluster discovery and SSH use the invoking user's SSH config/known_hosts where available; `sudo -E` is still recommended so the user's SSH agent socket is preserved.
- **Experimental Kearuga Labs update textmark**: interactive update screens now use a compact colour Kearuga Labs ASCII/Unicode textmark instead of reusing the White Mage portrait, while the main guided setup retains the established White Mage branding.
- **GB10-aware memory-pressure watchdog**:
  - composite pressure signals using `MemAvailable`, `MemFree`, conservative GB10 accounting, PSI, allocation-drain rate, swap-drain rate, and order-10 fragmentation;
  - non-lethal file-cache reclaim and conditional memory compaction by default;
  - dry-run victim logging before any kill mode is enabled.
- **Optional guarded OOM mode** through explicit `apply oom`:
  - NVML per-process GPU-memory attribution where available;
  - `/dev/nvidia*` plus reduced-`VmSize` fallback when NVML evidence is unavailable or stale;
  - protected-process exclusions, SIGTERM before SIGKILL, cooldowns, and rolling kill-rate limits;
  - configurable watchdog soft/hard floors.
- **Configurable earlyoom backstop**:
  - swap-aware 3 GiB SIGTERM / 1.5 GiB SIGKILL default;
  - explicit expert `--oom-policy ram-only` mode;
  - configurable TERM/KILL floors, workload prefer regex, critical-service avoid regex, and optional process-group killing.
- **earlyoom configuration preservation**: safe existing user flags, report interval, and custom prefer/avoid regexes are retained while managed thresholds/policy are replaced. Malformed or shell-expansion-shaped configuration is refused rather than rewritten silently.
- **New explicit targets** outside the default setup:
  - `protect`: SSH listener, journald, and user-slice memory/CPU/IO weighting without strong SSH OOM-score immunity;
  - `driver --coherent-mode numa|driver`: opt-in NVIDIA coherent-memory module configuration with initramfs regeneration and rollback;
  - `cppc`: opt-in CPPC `auto_sel_mode` enablement only when the running kernel exposes the parameter in the disabled state;
  - `docker`: NVIDIA runtime, bounded logs, high file-descriptor limit, and unlimited memlock hardening;
  - `wifi`: NetworkManager Wi-Fi power-save disablement where applicable;
  - `persistence`: NVIDIA persistence service enablement;
  - `kdump`: explicit crashkernel/kdump memory-reclaim option.
- **Hardware safety guards**:
  - display-memory writes are skipped when NvidiaDispFrm EFI variables are not exposed;
  - headless boot warns or refuses when a loaded fan-control module has no active fan daemon;
  - high watermarks explain how they change the `MemAvailable` baseline used by memory protection.
- **Expanded read-only status reporting**:
  - GPU throttle reasons, power, and temperature;
  - firmware versions, fan RPM/temperature state, CPPC state, coherent-memory mode, systemd-oomd state, effective earlyoom arguments, watchdog mode, kdump state, NVIDIA persistence, managed protection state, ConnectX topology, and competing tuner services.
- **ConnectX-7 network diagnostics** in `status`/`doctor`, including MTU, operational state, rail-count notes, and passive topology evidence. No network mutation is performed.
- Additional conservative service coverage for `cups.path` and GNOME remote desktop.
- A 4096 MiB expert memory-reserve preset, accompanied by headroom/watchdog interaction warnings.

### Changed

- **Guided-interface redesign**: the splash is now the whitemage face alone with progressive detection lines, and the main menu drops the art entirely in favour of a single scannable recommendation column with full-width rows. The detail section sits below a divider as a two-column panel — classification (Class/Why/Benefit) left, impact (Effect/Trade-off) right — with blank-row separation between entries, adaptive wrap clamping so nothing can overflow into the footer at any terminal height, and a graceful single-column fallback on compact terminals. Effect descriptions are rewritten in consistent plain language ("Applies immediately; persists across reboots") with exact managed file paths moved to the review screen where pre-mutation audit detail belongs, and capitalisation is standardised across the guided screens.
- **Standard measurement prompt**: harness measurements now use one fixed composite prompt exercising maths, coding, and prose in a single generation — no user prompting needed — with engine token budgets raised so the prose section is not truncated.
- v0.4 branding/versioning now identifies the utility as Local AI System Optimiser `0.4`; internal compatibility names and rollback-state paths remain unchanged so existing v0.2/v0.3 installations continue to work.
- PCIe NVIDIA stable choices hide GB10 dashboard/display/memory concepts; the TUI baseline line, fallback wizard, target validation, and experimental menu adapt to the detected platform.
- PCIe clock tuning accepts a broader 300–4000 MHz validation range and offers broader TUI presets, while GB10 keeps the 1800–3003 MHz bounds and 2200 MHz maintainer-directed default.

- `oom` is no longer part of the implicit one-shot setup. It is a separate explicit decision because victim selection is inherently workload- and risk-specific.
- OOM victim selection no longer defaults to llama.cpp/Ollama/vLLM process names; generic memory/GPU evidence is used unless the user explicitly supplies `--oom-prefer` policy.
- earlyoom is no longer presented as the primary GB10/UMA defender. It is a conventional-memory backstop behind the GB10-aware watchdog.
- SSH is deliberately not given strong negative OOM-score protection. SSH-launched inference processes can inherit that protection and hide the real memory consumer.
- OOM service protection now focuses on NetworkManager, systemd-resolved, journald, logind, dbus, earlyoom, and watchdog guard configuration.
- SSH discovery used by cluster mode does not accept new host keys automatically. Unknown hosts must first be trusted through normal SSH use or explicit `--host` setup.
- Remote application forwarding now includes the v0.3 OOM/watchdog/coherent-memory options plus v0.4 power-limit, GPU-index, Apple, Linux-power, AMD power-level/power-cap/device/shared-memory options needed to reproduce the selected plan. Multi-host forwarding can use OpenSSH ProxyJump without turning the relay into an unattended agent.
- Display rollback and status reporting distinguish unsupported firmware from unavailable reservation status.
- The memory TUI includes expert 4096 MiB selection rather than implying it is a normal recommendation.

### Fixed

- **Cross-platform repeat-apply correctness**: `time`, `memory`, `oom`, `storage`, `thp`, `protect`, `wifi`, `persistence`, `headless`, `macgpu`, `macpower`, `amdpower`, `amdpowercap`, `amdmem`, `linuxpower`, and `intelpowercap` now avoid redundant writes/service restarts when the requested state already matches, while preserving necessary watchdog/service reloads when real configuration changes.
- **Final third-pass safety hardening**: legacy GPU persistent units migrate without dropping temporarily absent stable PCI/UUID entries, static/indirect time/kdump units use stop-only semantics, runtime-enabled SSH sockets count as recovery paths, strict remote validation uses the same sudo capability as apply, key/agent SSH runs in the sudo-invoking user's context, headless rollback keeps irreversible firmware truthfully visible, Linux status reports applied targets, strict SSH trust/discovery honours `known_hosts2`, chrony avoids mutation when `rtcsync` is already absent, and the installer reports user-path temporary-file failures.
- OOM validation now reads existing earlyoom configuration during dry-run/strict validation instead of assuming an empty file, so unsafe custom arguments are caught before mutation.
- Storage ambiguity messages no longer call SATA/Virtio/xvd/mmc devices NVMe, relay setup preserves a separately entered sudo password, leaving cluster mode clears stale remote credentials, and obsolete single-value/discovery GPU helpers were removed.
- **Third-pass correctness hardening**: per-host benchmark evidence IDs, aggregated remote validation failures, local Intel capability preflight, strict PCI/boot-ID/input validation, streaming remote timeout completion, positive-only token evidence, multi-GPU NVML memory accounting, secure watchdog interpreter selection, administrator OOM-score victim weighting, and durable atomic update/rollback-state writes.
- **Post-audit trust/platform hardening**: state directories are now created with safe permissions despite permissive umasks, installer provenance metadata writes/removal use the same symlink/ownership/mode validation as runtime state access, the built-in memory benchmark initialises using the real system page size on large-page kernels, AMD power-cap validation now enforces the exact factory-default microWatt ceiling, NVIDIA clock apply now fails when a selected GPU disappears from post-write verification despite a usable driver query, GPU index selection now normalises whitespace/case consistently, modprobe conflict scanning now understands kmod backslash-newline continuations, bracketed SSH targets without explicit ports now use the canonical endpoint for SSH-config port lookup, trusted-peer discovery now understands OpenSSH `Host=`/`Include=` syntax, OOM regex validation now rejects bracket-expression backslashes that earlyoom and the memory guard interpret differently, checkout update/provenance Git operations now use the same neutralised Git configuration environment as official revision lookup, including repository/executable override variables; installer provenance uses an isolated Git environment and skips root-owned or unknown-ownership checkouts rather than running repository-controlled Git commands with unnecessary privilege. GRUB crashkernel stripping now preserves trailing shell comments and understands shell line continuations instead of treating comments as active boot configuration or missing continued assignments, AMD `amdpower` validation now checks the selected controlled devices rather than accepting an unrelated integrated GPU elsewhere in a mixed system, and root-storage detection now refuses multi-parent LVM/RAID roots instead of silently tuning only the first underlying disk. Explicitly confirmed firmware updates now pass fwupd's own noninteractive confirmation flag, so approved remote/noninteractive firmware applies cannot stall behind a second hidden prompt while interactive applies still see fwupd's device-specific warnings. The release notes now consistently identify v0.3.0 as the current stable `main` release and describe its remaining hardware-validation gaps accurately.

- **Post-U483 audit hardening**: incomplete remote rollback now prints exact host-specific manual recovery commands, official Git update/provenance operations strip every ambient `GIT_*` override rather than relying on an incomplete denylist, and the generated memory watchdog preserves RSS/VmSize evidence for processes whose names contain non-UTF-8 bytes. Fresh states created by no-op applies can no longer be mistaken for legacy all-target rollback history, modprobe conflict checks now refuse custom module `install` command ownership, and initramfs failure recovery no longer regenerates unrestored configuration when a rollback baseline is absent. SSH endpoint deduplication now respects configured non-default ports and hyphen-leading aliases.

- Remote target menus no longer inherit the controller's hardware when a probe is absent or unsuccessful; unprobed targets are treated as unknown until validation.
- Fallback single-host entry now probes the remote platform before showing recommendations, and returning to local/cluster mode clears stale remote detection.
- AMD detection handles multi-digit card names, avoids connector-shaped false positives, does not treat unknown VRAM reporting as proof of integrated memory, and refuses explicit `amdmem` use on discrete-only topology.
- NVIDIA inventory skips malformed rows instead of silently treating them as GPU 0; remote power-capability detection requires min/max constraint fields and handles multi-line GPU output.
- Experimental menus hide unsupported remote options, preserve full asynchronous probe details for trusted peers, cache capability detection instead of repeatedly probing during TUI redraws, and no longer trap users when no experimental option exists.
- Final review now shows exact tuned values and device/GPU selectors across the TUI, fallback wizard, and noninteractive confirmation.
- Apply help no longer crashes when formatting the `%` power-limit default.
- Power rollback now merges first-observed limits across separate per-GPU applications instead of forgetting later GPUs.
- Benchmark evidence now drains noisy benchmark pipes without deadlock, preserves independent successful metrics across partial failures, shows absolute before/after values, survives first-use state-directory creation, keeps apply evidence visible beside later standalone results, parses pretty-printed JSON token-rate fields, and retains only a bounded output tail for very noisy commands.
- AMD power/cap writes are read back so driver clamping or silent non-application is visible.
- Storage readahead writes are read back so kernel/device clamping is visible.
- Intel xe power-cap mutation now rejects a recorded/current zero limit because zero disables protection rather than representing a safe rollback value.
- New managed-file comments use the primary `systemoptimiser` name while rollback/idempotence continues to recognise legacy `sparktuner`/`dgxgb10tweak` markers.
- Headless recovery detection now requires boot-persistent SSH activation rather than merely a currently running but disabled service, and `protect` supports both `ssh.service` and `sshd.service` naming.
- GPU rollback recognises systems where only the newer per-GPU clock map exists.

- earlyoom package defaults can no longer run briefly with unmanaged settings: configuration and protection drop-ins are written before package installation, and installation is still triggered when an unmanaged binary exists without `earlyoom.service`.
- Root SSH targets now run the remote payload directly without requiring sudo semantics or piping an unneeded sudo password into the apply process.
- Read-only remote `status` no longer verifies a sudo password it does not need.
- Benchmark output truncation is disclosed whenever output is discarded, and stale partial metrics from a prior target are no longer merged into a newer after-measurement as if they were fresh evidence.
- The `core` alias now remains a low-impact baseline on PCIe NVIDIA systems instead of inheriting high-impact headless/service-reduction setup targets.
- Persistent multi-GPU NVIDIA clock/power units now attempt every selected GPU even when one command fails, report failure accurately, and remain parseable for later subset merges.
- Rollback now verifies AMD/Intel power-cap restoration, treats malformed or missing GPU/CPU/storage rollback knobs as incomplete instead of silently successful, and rejects malformed per-GPU clock maps.
- Remote failure handling now attempts interrupted rollback after any unconfirmed remote apply exit, not only SSH transport failure, and unreadable rollback state is surfaced explicitly rather than mistaken for a clean no-op.
- CPU uncapped setup refuses to remove the persistent cap when runtime cpufreq policies are unavailable, avoiding a boot-only uncapped state the user did not ask for.
- The installer refuses to overwrite an unrelated existing `systemoptimiser` executable and cleans temporary alias links after symlink failures.
- Manual CLI host lists no longer accidentally expand into auto-discovered cluster peers.
- Benchmark token results printed on stdout now win over unrelated numeric stderr noise, and zero available-memory telemetry is preserved instead of being dropped as missing.
- The TUI display-memory copy now refreshes when toggling headless changes its automatic default.
- The watchdog no longer broadly protects `java` processes by default, which could have hidden runaway inference services from victim selection; spaced `EARLYOOM_ARGS` assignments are also replaced correctly.
- NVIDIA power/clock writes, CPU frequency restoration, memory sysctls, THP writes, and rollback paths now verify kernel/driver readback; incomplete THP sysfs controls and built-in NVIDIA kernel drivers are rejected instead of producing partial or ineffective experiments.
- Remote SSH interruption, exceptions, nonzero exits, and timeouts now trigger interrupted-target rollback more consistently; non-streaming remote operations are time-bounded, same-machine/duplicate boot-ID targets are refused, and remote undo no longer takes an irrelevant controller-side lock.
- Managed-file rollback restores extended attributes after final owner/mode restoration so ownership and permission changes cannot strip ACLs or file capabilities, reapplies permission bits after ownership changes, and refuses files whose xattrs cannot be listed rather than silently losing metadata.
- The memory watchdog service refuses user-controlled Python interpreters, benchmark shells start in the invoking user's home where possible, the memory-copy benchmark preflights memory headroom, and token parsing prefers explicit token-rate evidence over trailing numeric noise.
- CLI/service input handling normalises `--display` GB suffixes and whitespace around uncapped CPU/GPU values, and service reduction validates custom fwupd schedule ownership before stopping services.
- Watchdog compaction startup behaviour, repeat-apply state handling, remote option forwarding, interrupted-apply journaling, managed-file restoration, and target-boundary Ctrl+C handling were hardened across the v0.3 audit.
- Docker hardening validates merged daemon configuration before writing or restarting Docker.
- Self-update installation validates downloaded payloads, handles checkout/update failure modes more safely, and records install metadata.
- EFI immutable flags, GRUB crashkernel stripping, firmware-refresh schedules, service restoration, clock rollback, and managed-file rollback fidelity were corrected through focused audit fixes.
- RepoBeagle test-path findings were resolved; the scanner workflow is pinned to v1.205.0.
- Rollback now verifies restored memory sysctls, cpufreq values, NVIDIA locked clocks, and NVIDIA power limits instead of trusting writes that the kernel or driver may reject.
- EFI display-request writes are read back, Intel xe inventory prefers power-cap hwmon devices, watchdog Python interpreters must not be group/other-writable, wildcard NVIDIA power units no longer emit invalid `-i None` commands, and NVML process enumeration cannot grow unbounded.
- CPU rollback orders cpufreq minimum/maximum restoration dynamically around the current kernel envelope, SSH boot-recovery detection treats static services conservatively, protection targets the active SSH daemon, chrony rollback no longer mistakes a newly installed package for a pre-existing service, and streaming remote apply is time-bounded.
- Benchmark inference parsing prefers explicit cross-stream token-rate evidence, replacement reports stay newest for retention pruning, empty `--gpu-index` input has a specific error, and spaced `--display 0.5 GB` input is accepted.
- Active memory-watchdog daemons are restarted after watchdog code/unit updates, unsupported `memory.reclaim` swappiness syntax falls back to plain reclaim, remote sudo-password undo streaming is time-bounded, and remote commands use the same PATH policy verified by SSH probes.
- Existing earlyoom `EARLYOOM_ARGS` are now interpreted as systemd EnvironmentFile data rather than shell text: regex quotes no longer become part of the pattern, regex backslashes survive systemd's two parsing layers, and quoted multi-word legacy input is rejected conservatively instead of being misparsed.
- Command timeout/cancellation now remains bounded and correctly classified even when a process group refuses to exit after SIGKILL, and service rollback treats `activating`/`deactivating` units according to their intended final state.
- Benchmark inference output treats stdout as the authoritative result stream ahead of stderr progress noise, accepts bounded `tokens/sec` spelling without matching lookalike suffixes, and interrupted apply evidence is annotated with interruption time/error instead of looking merely unfinished.
- Input validation now rejects empty scripted mode/cap values and duplicate NVIDIA/AMD selectors, accepts whitespace before percent signs, matches Intel PCI domains with omitted leading zeroes, and skips missing GRUB configuration cleanly during portable kdump dry runs.

- **Fifth-pass audit hardening and UX polish** (140 validated entries): SSH endpoint identity handles `@`-containing usernames and IPv6 literals with custom ports; benchmark token parsing accepts comma-grouped rates and rejects partial numerics; cluster preflight covers local CPPC energy-preference capability with per-host revalidation; Mac power validation is charger-aware; TUI platform choices rebuild on target-mode changes; systemd unit generation, NVIDIA CSV parsing, locked-clock telemetry rows, and CPPC autonomous-mode recognition were corrected; OOM regex validation enforces earlyoom/Python parity including word boundaries; remote rollback honours passwordless sudo; dry-run output is truthful for EFI writes and now shows the exact file content being written; mistyped apply targets and `--skip` names suggest the closest valid target; first-run `status` points at guided setup; noninteractive setup and rollback report the root requirement before internal errors; bare `reset` with nothing recorded short-circuits instead of walking every target; rollback no longer prints duplicate per-file noise; `clean`/`maintain` report the memory they actually freed; Wi-Fi effect copy is truthful about reapply timing; interactive cluster overrides, dead watchdog helpers, fallback benchmark state, and wizard reconfirmation gaps were corrected throughout.

### Security

- Cluster discovery is limited to SSH config/known_hosts candidates and does not scan arbitrary networks.
- Strict host-key checking is used for cluster discovery and subsequent discovered-peer payload transfer after trust has been established. Manual multi-host targets are probed before mutation, and relay mode requires key/agent authentication.
- Existing earlyoom configuration containing unsafe shell expansion or quoting is rejected instead of being copied into a managed unit environment.
- `protect` uses resource weighting rather than making SSH or its child process tree effectively unkillable.
- Password mode remains controller-side only: passwords are not written to rollback state, logs, shell history, or the remote payload.
- No telemetry, analytics, hidden endpoints, or author-operated upload surface were added.

### Documentation

- Added v0.4 RTX/local-AI positioning, hardware support matrix, power/clock examples, rollback rows, safety bounds, evidence-matrix references, and platform-gating explanations to the README.
- Added a README “What is new in v0.3” section, release-notes table, cross-Spark usage, target reference rows, reboot notes, and opt-in examples.
- Expanded `docs/research.md` with the memory/OOM architecture, preflight detection, topology heuristic limitations, hardware guards, and cross-Spark design constraints.
- Updated `PRIVACY.md` for passive local detection and trusted cluster discovery.
- Updated `AGENTS.md` so verification agents treat driver, CPPC, and protect as explicit high-impact targets.

### Credits

- **malvavisc0** — diagnostics, firmware/fan guards, CPPC/coherent-memory research, earlyoom-preservation prototype, and competing-tuner detection in [PR #25](https://github.com/0xWhiteMage/DGX-Spark-GB10-SystemOptimiser/pull/25). The v0.3 implementation adapts that work to the post-issue-#17 memory architecture.
- **javierbits** — cross-Spark detection/sync idea in [issue #26](https://github.com/0xWhiteMage/DGX-Spark-GB10-SystemOptimiser/issues/26).
- Existing community optimisation credits remain in the README and `docs/research.md`.

### Hardware-validation status

v0.4 additionally requires physical RTX 20/30/40/50 validation for inventory field compatibility, VBIOS power boundaries, multi-GPU clock capture/rollback, persistence behaviour, PCIe idle-vs-load link interpretation, and mixed-driver query fallbacks. No physical RTX validation has been performed in this branch yet.

The following physical GB10 validation gaps remain even though v0.3.0 has been released: NVML victim attribution under real UMA pressure, watchdog timing on allocation ramps, ConnectX topology heuristics on direct and switched fabrics, CPPC behaviour on affected kernels, coherent-memory mode workload impact, fan/headless interactions across OEM firmware, initramfs rollback, and sequential SSH sync against real Spark peers.

## [0.3.0] - 2026-12-15

> **Status:** merged stable v0.3 release on `main`; builds report `v0.3`. The short-lived v0.3.0–v0.3.3 public pre-release tags/releases were deleted on 2026-12-14 and are retained below only as historical implementation notes, not as supported releases. Physical GB10 and multi-Spark validation remains limited as documented in the detailed pre-merge implementation notes below.

### Added

- Adaptive OS/kernel/DGX/driver/firmware preflight detection, passive ConnectX topology classification, display EFI capability, fan-controller state, and CPPC capability detection.
- Read-only `doctor` diagnostics for throttle symptoms, firmware/fans, memory pressure, OOM conflicts, display support, direct-fabric MTU warnings, and detected Basalt/Qwen4 experimental-prefill guidance.
- Additional read-only GB10 diagnostics for CPPC delivered-frequency samples, NVIDIA kernel/userspace driver mismatch, recent Xid/fallen-off-bus/GSP kernel-log evidence, cgroup `dmem` device-memory registration, swappiness/page-cluster/swap/zswap policy, RoCE MTU exposure, core-dump readiness, 64 KiB-kernel mmap caveats, and narrowly scoped `kho=off` multi-node validation guidance.
- UMA-aware memory-pressure guarding, configurable earlyoom backstop, one-shot multi-Spark apply, explicit opt-in `protect`, `driver`, `cppc`, and evidence-labelled experimental paths.
- Scrollable exact target/step/warning review, in-TUI apply progress, trusted-peer discovery, strict SSH host-key trust, relay support, frozen reviewed targets, interrupted-host rollback, and completed-peer rollback.
- Explicit `rec` markers for research-backed default values: CPU 3000 MHz, GPU 2200 MHz, memory 512 MiB/watermark 100, and contextual display memory (`Auto` desktop or 0.5 GB headless).

### Changed

- Guided TUI hierarchy and symbolism are standardised around theme-adaptive foregrounds, cyan selection, explicit key labels, aligned experimental evidence columns, wider input panels, and more useful live apply output.
- Final review, fallback wizard, help, input, and apply copy use consistent capitalisation, display-memory units, explicit `Warning:`/`Note:` labels, and clear outcome values such as `Graphical`/`Multi-user` and `Keep`/`Disable`.
- Benefit/trade-off guidance now follows the actual selected CPU, GPU, memory, display, services, headless, and Dashboard values and identifies recommended, efficient-alternative, custom, and above-recommended choices.
- README walkthroughs, screenshots, GIFs, security policy, evidence notes, and branch/release hygiene documentation are consolidated around the single v0.3 milestone.

### Fixed

- `driver`/`cppc` now refuse conflicting external modprobe configuration instead of guessing precedence, CPPC writes persistence even when already enabled at runtime, and built-in `cppc_cpufreq` kernels are rejected rather than receiving a non-functional modprobe option.
- Narrow terminals no longer hard-break wizard rules, prompts, review paths, help text, input prompts, recommendation titles, or continuation indentation.
- Hostname-only comma-separated cluster entry no longer prompts for a redundant bare-IP SSH username.
- RepoBeagle v1.205.0 scan hygiene is green for the current source tree.
- Dashboard dependency and boolean-row outcomes are explicit rather than ambiguous.

## [0.3.3-preview] - 2026-12-14

> **Status:** deleted v0.3.3 preview tag; historical notes only. It was never merged into `main`. Physical GB10 and multi-Spark validation remains limited as documented in the pre-merge implementation notes below.

### Changed

- Guided TUI hierarchy and symbolism are more consistent: cyan accent selection, theme-adaptive default foregrounds, explicit key labels, a wider input panel, aligned experimental evidence columns, and more room for live apply output.
- Final review and fallback-wizard copy now use consistent capitalisation, display-memory units, explicit `Warning:`/`Note:` labels, and cleaner action wording.
- README walkthrough media is regenerated for the polished interface.

### Fixed

- Narrow terminals no longer hard-break fallback wizard rules, prompts, review paths, help text, or continuation indentation.
- Input prompts and recommendation titles ellipsise instead of silently losing characters.
- Benefit/trade-off copy now follows the actual CPU, GPU, memory, display, services, headless, and Dashboard selections instead of occasionally describing a different value or outcome.
- Boolean rows now show their outcome (`Graphical`/`Multi-user`, `Keep`/`Disable`) and the Dashboard row explains its Idle Services dependency.
- The compact apply layout gives enough width for the dry-run completion line and more command context.

## [0.3.2-preview] - 2026-12-14

> **Status:** deleted v0.3.2 preview tag; historical notes only. It was never merged into `main`. Physical GB10 and multi-Spark validation remains limited as documented in the pre-merge implementation notes below.

### Added

- Real-terminal README walkthroughs for the experimental evidence/acknowledgement flow and multi-Spark comma-list/review flow, alongside the existing guided setup GIF.
- Explicit documentation of what each walkthrough demonstrates and a pointer that the command reference remains the complete function list.

### Fixed

- Hostname-only comma-separated cluster entry no longer prompts for a redundant bare-IP SSH username. Bare-IP lists still ask once for the shared SSH user.

### Notes

- The preview tags were later deleted because they were created before the v0.3 milestone was merged; they must not be treated as supported releases.

## [0.3.1-preview] - 2026-12-14

> **Status:** deleted v0.3.1 preview tag; historical notes only. It was never merged into `main`. Physical GB10 and multi-Spark validation remains limited as documented in the pre-merge implementation notes below.

### Fixed

- Replaced hard-coded temporary-path and credential-shaped test literals with test constants so the exact source tree scans GREEN with upstream RepoBeagle v1.205.0 in full Docker mode.
- Refreshed release metadata and documentation to identify v0.3.1 as the current supported release.

### Notes

- `sparktuner` runtime behaviour is unchanged from v0.3.0 apart from the reported version; v0.3.1 was a scan/test-hygiene and release-evidence patch preview.
- The preview tags were later deleted because they were created before the v0.3 milestone was merged; they must not be treated as supported releases.

## [0.3.0-preview] - 2026-12-14

> **Status:** deleted v0.3.0 preview tag; historical notes only. It was never merged into `main`. Physical GB10 and multi-Spark validation remains limited; see the hardware-validation status in these notes.

### Added

- **Adaptive preflight detection** before local and remote apply:
  - OS, kernel, DGX release where present, NVIDIA driver, and firmware versions where exposed through fwupd;
  - passive ConnectX-7 fabric classification as `standalone-or-unlinked`, `switchless-likely`, `switchless-possible`, `switched-likely`, `unknown`, or `no-connectx`;
  - display EFI-variable capability, fan-controller/daemon state, and CPPC `auto_sel_mode` capability.
- **`sparktuner doctor`**: read-only diagnostics for GPU throttle symptoms, the USB-PD low-clock latch pattern, firmware/fan state, CPPC state, conservative memory headroom, competing OOM daemons, display support, and direct-fabric MTU warnings.
- **Basalt Qwen4 prefill advisory**: when a local `Qwen4-Basalt-NVFP4` checkout is detected, `doctor` surfaces the upstream experimental `-- --exp prefill_p2=1` evidence and warns that it is fast-lossy, runtime-owned, and manually opt-in; sparktuner does not edit harness launch files.
- **`sparktuner cluster`**: local fabric topology summary plus discovery of trusted GB10 peers already present in SSH config/known_hosts.
- **One-shot multi-Spark apply** through `apply --cluster` or `--hosts`:
  - applies the same explicit target plan to discovered trusted peers and/or comma-separated manual hosts one at a time;
  - can include the local Spark first through `--include-local`; the TUI does this automatically on a GB10 controller;
  - probes and green-lights every host before any mutation, including passwordless sudo where noninteractive application requires it;
  - copies only a temporary remote payload and removes it afterwards;
  - uses existing key/agent trust and strict host-key checking for discovered peers;
  - supports `--ssh-via`/`--via` OpenSSH ProxyJump relay mode when peers are reachable through one bastion Spark;
  - requires interactive confirmation or `--yes`;
  - stops after the first host failure, attempts interrupted-host rollback, and rolls back already completed peers best-effort;
  - freezes the exact reviewed host list before mutation.
- **Low-friction cluster TUI controls**: `c` toggles trusted cluster mode, `i` accepts comma-separated host/IP lists, `L` controls local-machine inclusion, and `v` configures an optional SSH relay.
- **Evidence-labelled experimental optimisation menu**:
  - stable recommendations remain separate from experiments in the TUI and fallback wizard;
  - experiments are off by default, progressively disclosed, and require an explicit acknowledgement before entering final review;
  - each experiment states evidence maturity, benefit, trade-off, risk, and rollback expectations;
  - final review repeats the exact experimental targets before mutation.
- **Experimental `thp` target**: transparent-hugepage `never` mode can be tested explicitly for fragmentation/pressure-sensitive workloads; it is applied immediately, persisted through tmpfiles, reversible, and warned as bandwidth/workload-dependent.
- **Friction-reduced guided setup UX**:
  - bare `sparktuner` opens the same guided setup as `sparktuner setup`;
  - trusted SSH peer discovery runs in the background instead of blocking menu startup;
  - invalid/empty target and discovery states produce visible notices;
  - Enter opens a scrollable final review of exact target(s), selected steps, persistent file/service effects, and prioritised safety warnings instead of applying immediately;
  - headless boot, idle-service reduction, DGX Dashboard disabling, and the OOM guard are explicit opt-ins rather than guided defaults;
  - completion output repeats verification, reboot, rollback, firmware, and headless recovery instructions after curses exits;
  - the apply screen identifies the current cluster host and explains Ctrl+C stop/rollback behaviour;
  - `?` opens in-TUI key help;
  - fallback prompts and the final plain-text review show exact manual cluster hosts;
  - local root requirements are detected before users spend time answering the full fallback questionnaire.
- **sudo-aware SSH trust**: when launched through sudo, cluster discovery and SSH use the invoking user's SSH config/known_hosts where available; `sudo -E` is still recommended so the user's SSH agent socket is preserved.
- **GB10-aware memory-pressure watchdog**:
  - composite pressure signals using `MemAvailable`, `MemFree`, conservative GB10 accounting, PSI, allocation-drain rate, swap-drain rate, and order-10 fragmentation;
  - non-lethal file-cache reclaim and conditional memory compaction by default;
  - dry-run victim logging before any kill mode is enabled.
- **Optional guarded OOM mode** through explicit `apply oom`:
  - NVML per-process GPU-memory attribution where available;
  - `/dev/nvidia*` plus reduced-`VmSize` fallback when NVML evidence is unavailable or stale;
  - protected-process exclusions, SIGTERM before SIGKILL, cooldowns, and rolling kill-rate limits;
  - configurable watchdog soft/hard floors.
- **Configurable earlyoom backstop**:
  - swap-aware 3 GiB SIGTERM / 1.5 GiB SIGKILL default;
  - explicit expert `--oom-policy ram-only` mode;
  - configurable TERM/KILL floors, workload prefer regex, critical-service avoid regex, and optional process-group killing.
- **earlyoom configuration preservation**: safe existing user flags, report interval, and custom prefer/avoid regexes are retained while managed thresholds/policy are replaced. Malformed or shell-expansion-shaped configuration is refused rather than rewritten silently.
- **New explicit targets** outside the default setup:
  - `protect`: SSH listener, journald, and user-slice memory/CPU/IO weighting without strong SSH OOM-score immunity;
  - `driver --coherent-mode numa|driver`: opt-in NVIDIA coherent-memory module configuration with initramfs regeneration and rollback;
  - `cppc`: opt-in CPPC `auto_sel_mode` enablement only when the running kernel exposes the parameter in the disabled state;
  - `docker`: NVIDIA runtime, bounded logs, high file-descriptor limit, and unlimited memlock hardening;
  - `wifi`: NetworkManager Wi-Fi power-save disablement where applicable;
  - `persistence`: NVIDIA persistence service enablement;
  - `kdump`: explicit crashkernel/kdump memory-reclaim option.
- **Hardware safety guards**:
  - display-memory writes are skipped when NvidiaDispFrm EFI variables are not exposed;
  - headless boot warns or refuses when a loaded fan-control module has no active fan daemon, when a hot 0-RPM fan state is detected, or when no SSH/socket recovery path is visible unless `--force` is explicit;
  - standalone firmware update requires interactive confirmation or deliberate `--yes`;
  - high watermarks explain how they change the `MemAvailable` baseline used by memory protection.
- **Expanded read-only status reporting**:
  - GPU throttle reasons, power, and temperature;
  - firmware versions, fan RPM/temperature state, CPPC state, coherent-memory mode, systemd-oomd state, effective earlyoom arguments, watchdog mode, kdump state, NVIDIA persistence, managed protection state, ConnectX topology, and competing tuner services.
- **ConnectX-7 network diagnostics** in `status`/`doctor`, including MTU, operational state, rail-count notes, and passive topology evidence. No network mutation is performed.
- Additional conservative service coverage for `cups.path` and GNOME remote desktop.
- A 4096 MiB expert memory-reserve preset, accompanied by headroom/watchdog interaction warnings.

### Changed

- `oom` is no longer part of the implicit one-shot setup. It is a separate explicit decision because victim selection is inherently workload- and risk-specific.
- earlyoom is no longer presented as the primary GB10/UMA defender. It is a conventional-memory backstop behind the GB10-aware watchdog.
- SSH is deliberately not given strong negative OOM-score protection. SSH-launched inference processes can inherit that protection and hide the real memory consumer.
- OOM service protection now focuses on NetworkManager, systemd-resolved, journald, logind, dbus, earlyoom, and watchdog guard configuration.
- SSH discovery used by cluster mode does not accept new host keys automatically. Unknown hosts must first be trusted through normal SSH use or explicit `--host` setup.
- Remote application forwarding now includes the v0.3 OOM/watchdog and coherent-memory options needed to reproduce the selected plan. Multi-host forwarding can use OpenSSH ProxyJump without turning the relay into an unattended agent.
- Display rollback and status reporting distinguish unsupported firmware from unavailable reservation status.
- The memory TUI includes expert 4096 MiB selection rather than implying it is a normal recommendation.

### Fixed

- earlyoom package defaults can no longer run briefly with unmanaged settings: configuration and protection drop-ins are written before package installation.
- Watchdog compaction startup behaviour, repeat-apply state handling, remote option forwarding, interrupted-apply journaling, managed-file restoration, and target-boundary Ctrl+C handling were hardened across the v0.3 audit.
- Docker hardening validates merged daemon configuration before writing or restarting Docker.
- Self-update installation validates downloaded payloads, handles checkout/update failure modes more safely, and records install metadata.
- EFI immutable flags, GRUB crashkernel stripping, firmware-refresh schedules, service restoration, clock rollback, and managed-file rollback fidelity were corrected through focused audit fixes.
- RepoBeagle test-path findings were resolved; the scanner workflow is pinned to v1.205.0.

### Security

- Cluster discovery is limited to SSH config/known_hosts candidates and does not scan arbitrary networks.
- Strict existing host-key trust is used for discovered peers, manual SSH targets, and relay mode. New hosts must first be verified through normal SSH use; the error message gives that recovery instruction instead of silently trusting a changed key.
- Shared remote sudo passwords are prompted once for a multi-host run and kept in memory only. Remote payloads are invoked through `python3` so `noexec` temporary mounts do not silently break application.
- Rollback state corruption and malformed interrupted-apply journals fail closed with instructions to preserve the rollback originals before moving state aside.
- Existing earlyoom configuration containing unsafe shell expansion or quoting is rejected instead of being copied into a managed unit environment.
- `protect` uses resource weighting rather than making SSH or its child process tree effectively unkillable.
- Password mode remains controller-side only: passwords are not written to rollback state, logs, shell history, or the remote payload.
- No telemetry, analytics, hidden endpoints, or author-operated upload surface were added.

### Documentation

- Added a README “What is new in v0.3” section, release-notes table, cross-Spark usage, target reference rows, reboot notes, and opt-in examples.
- Expanded `docs/research.md` with the memory/OOM architecture, preflight detection, topology heuristic limitations, hardware guards, and cross-Spark design constraints.
- Updated `PRIVACY.md` for passive local detection and trusted cluster discovery.
- Updated `AGENTS.md` so verification agents treat driver, CPPC, and protect as explicit high-impact targets.

### Credits

- **malvavisc0** ([@minimalvavisco](https://x.com/minimalvavisco)) — diagnostics, firmware/fan guards, CPPC/coherent-memory research, earlyoom-preservation prototype, and competing-tuner detection in [PR #25](https://github.com/0xWhiteMage/DGX-Spark-GB10-SystemOptimiser/pull/25). The v0.3 implementation adapts that work to the post-issue-#17 memory architecture.
- **javierbits** — cross-Spark detection/sync idea in [issue #26](https://github.com/0xWhiteMage/DGX-Spark-GB10-SystemOptimiser/issues/26).
- Existing community optimisation credits remain in the README and `docs/research.md`.

### Hardware-validation status

The following still require physical GB10 validation before v0.3 is promoted: NVML victim attribution under real UMA pressure, watchdog timing on allocation ramps, ConnectX topology heuristics on direct and switched fabrics, CPPC behaviour on affected kernels, coherent-memory mode workload impact, fan/headless interactions across OEM firmware, initramfs rollback, and sequential SSH sync against real Spark peers.

## [0.2.0] - 2026-12-10

### Added

- Rebranded `sparktuner` CLI with compatibility aliases.
- Guided White Mage TUI with target selection, tuning controls, progress display, plain-terminal fallback, and compact-layout support.
- Low-impact baseline for time sync and storage read-ahead, with CPU, GPU, memory, display, headless, services, and OOM presented as explicit choices.
- SSH target support using `user@host`, bare IPs, SSH config discovery, key/agent authentication, and optional controller-side password mode.
- Consent-based update check against the official GitHub `main` branch, branded loading/update flow, and safer update installation metadata.
- Configurable firmware metadata refresh scheduling.
- Ctrl+C handling with interrupted-apply journaling and best-effort rollback.
- Per-target `reset`/`undo` coverage for clock, memory, storage, display, service, and boot-target changes.
- RepoBeagle static safety scan and privacy documentation.
- Benefit-first README, animated TUI capture, optimisation credits, tuning reference table, British-English copy, research notes, and agent-audit instructions.

### Changed

- The recommended GPU clock default is 2200 MHz, with lower-efficiency presets and uncapped restoration available.
- CPU capping is topology-aware and applies only to Cortex-X925 P-core policies.
- Firmware updates remain manual and outside `setup`.
- Services are disabled rather than masked or package-purged.

### Fixed

- Numerous apply, rollback, remote, update, repeat-apply, firmware-schedule, EFI, and interrupted-TUI correctness issues found during the v0.2 audit series.

## [0.1.0] - 2026-12-09

### Added

- Initial dependency-free Python CLI for DGX Spark/GB10 day-one tuning.
- Dry-run and platform detection.
- chrony/RTC clock-latch mitigation.
- GPU clock capping and persistent systemd unit.
- Memory watermarks and earlyoom setup.
- Display-memory reservation request.
- NVMe read-ahead persistence.
- Headless boot and idle-service reduction.
- Manual firmware-update command.
- One-shot cache drop and memory compaction.
- Initial best-effort rollback state.

[0.4.0]: https://github.com/0xWhiteMage/DGX-Spark-GB10-SystemOptimiser/tree/v0.4.0
[0.3]: https://github.com/0xWhiteMage/DGX-Spark-GB10-SystemOptimiser/tree/v0.3
[0.3.3]: https://github.com/0xWhiteMage/DGX-Spark-GB10-SystemOptimiser/commit/6ed60f2c24eabcfdfa3fdc29a247be5f20ea5cbc
[0.3.2]: https://github.com/0xWhiteMage/DGX-Spark-GB10-SystemOptimiser/commit/8d81cb4cb5e74426b7bcc822ac8309ba7e033734
[0.3.1]: https://github.com/0xWhiteMage/DGX-Spark-GB10-SystemOptimiser/commit/f8b65940763eb9dececb70de3f679ae810044ec1
[0.3.0]: https://github.com/0xWhiteMage/DGX-Spark-GB10-SystemOptimiser/commit/635b95d2ce231189a37577d295c08a72a546803f
[0.2.0]: https://github.com/0xWhiteMage/DGX-Spark-GB10-SystemOptimiser/tree/main
[0.1.0]: https://github.com/0xWhiteMage/DGX-Spark-GB10-SystemOptimiser/tree/76155f5
