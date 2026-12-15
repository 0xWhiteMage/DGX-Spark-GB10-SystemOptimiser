# Changelog

All notable changes to DGX Spark / GB10 System Optimiser are documented here.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and published releases intend to follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html). `v0.3.0` is the current stable GB10 release. Dates use UTC.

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

[0.3]: https://github.com/0xWhiteMage/DGX-Spark-GB10-SystemOptimiser/tree/v0.3
[0.3.3]: https://github.com/0xWhiteMage/DGX-Spark-GB10-SystemOptimiser/commit/6ed60f2c24eabcfdfa3fdc29a247be5f20ea5cbc
[0.3.2]: https://github.com/0xWhiteMage/DGX-Spark-GB10-SystemOptimiser/commit/8d81cb4cb5e74426b7bcc822ac8309ba7e033734
[0.3.1]: https://github.com/0xWhiteMage/DGX-Spark-GB10-SystemOptimiser/commit/f8b65940763eb9dececb70de3f679ae810044ec1
[0.3.0]: https://github.com/0xWhiteMage/DGX-Spark-GB10-SystemOptimiser/commit/635b95d2ce231189a37577d295c08a72a546803f
[0.2.0]: https://github.com/0xWhiteMage/DGX-Spark-GB10-SystemOptimiser/tree/main
[0.1.0]: https://github.com/0xWhiteMage/DGX-Spark-GB10-SystemOptimiser/tree/76155f5
