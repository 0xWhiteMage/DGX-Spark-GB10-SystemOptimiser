# Agent instructions

Use this file when a user gives you this repository and asks you to verify it before using it on a supported NVIDIA GB10/DGX Spark or RTX Linux system, generic Linux system, AMD Radeon/Ryzen Linux system, or Apple Silicon macOS system.

## Verification comes first

Before applying anything:

1. Read the whole repository, especially `sparktuner`, `systemoptimiser`, `install.sh`, all alias wrappers, `README.md`, `docs/v0.4-local-ai-evidence.md`, `docs/research.md`, tests, and CI workflows.
2. Inventory every state-changing command, file write, package installation, service change, sysctl/udev/systemd change, UEFI variable write, SSH operation, self-update write, and network operation.
3. Confirm the code matches the documented behavior. Look for credential collection or exfiltration, hidden network endpoints, unexpected persistence, destructive filesystem operations, obfuscated payloads, unsafe shell interpolation, and changes outside the documented paths.
4. Check the rollback claims against the actual state captured in `/var/lib/dgxgb10tweak/state.json` on Linux or `/var/db/systemoptimiser/state.json` on macOS; call rollback best-effort, not complete.
5. Run read-only validation where possible: compile the Python file, run tests, inspect `--help`, and run `setup --dry-run --yes --allow-non-gb10` on a non-production machine. Do not treat a dry run on non-GB10 hardware as hardware validation. `bench` is measurement-only but deliberately creates short CPU/memory load and can run a user-supplied inference command, so do not run it during a strictly read-only audit without explicit approval.
6. Verify the target platform before any real apply: GB10/DGX Spark, PCIe NVIDIA/RTX Linux, generic Linux, AMD Radeon/Ryzen Linux, Intel-graphics Linux, or Apple Silicon macOS. Windows and Intel Macs are not tuning targets. Confirm platform gating before trusting the proposed target list; macOS accepts only optional `macheadless` plus explicit `macgpu`/`macpower`, and generic Linux must not receive GB10/NVIDIA mutations.

## Explain before mutation

Before applying, give the user a plain-language report containing:

- verdict: whether malicious or suspicious behavior was found;
- exactly what will change on their machine;
- which changes are persistent and which need reboot;
- benefits, trade-offs, rollback limits, and firmware caveats;
- anything not verified on physical GB10, RTX, AMD Radeon/Ryzen, or Apple Silicon hardware;
- the exact target machine and command you propose to run.

Do not apply changes until the user explicitly approves that exact plan.

## Safe execution rules

- Prefer `systemoptimiser setup --dry-run --yes` first and compare its plan with the audit.
- Use the TUI or explicit flags so the user can opt into high-impact items such as headless boot and service reduction only after understanding access/update consequences; guided setup leaves them off by default, while noninteractive `--yes` still accepts the server-oriented plan.
- Never run the firmware path unless the user separately and explicitly asks for it; firmware is not part of `setup`, is irreversible, and requires interactive confirmation or explicit `--yes` at its own command entry point.
- Treat benchmark evidence as noisy sequential measurement rather than proof of causation. Do not add a built-in llama.cpp/Ollama/vLLM/MLX/ROCm benchmark or download a model; real tokens/s requires the user's own explicit `--benchmark-command`. Warn that the command runs as the sudo-invoking user when available, otherwise inherits systemoptimiser privileges during bench/apply, must not embed secrets, may be visible in process lists while running, and is persisted only as a hash.
- Treat `docker` as service-disrupting and `kdump` as boot/crash-diagnostics changing; neither is part of `setup`, so do not apply them without explicit user approval.
- Treat `thp`, `oom`, `driver`, `cppc`, PCIe `power`, PCIe clock ceilings, `macgpu`, `macpower`, `amdpower`, `amdpowercap`, `amdmem`, `linuxpower`, and `intelpowercap` as experimental validation-limited targets (`driver`/`cppc` also regenerate initramfs and require reboot) and `protect` as service-resource-policy changing; none is part of default `setup`, so do not apply them without explicit user approval.
- Do not promote a mutating optimisation to a normal recommendation unless it has vendor documentation or reproducible evidence across independent systems, bounded downside, and rollback. Single-system, version-sensitive, anecdotal, or unvalidated ideas must remain experimental; runtime/model/backend-owned settings remain advisory. Read-only detection may be added earlier because it does not mutate the machine.
- Interactive setup may contact only the official GitHub repository over HTTPS (`git ls-remote` and raw file download) to compare the installed build with `main`; it must not update without explicit user approval. `--yes`, dry runs, `--no-update-check`, and `SYSTEMOPTIMISER_NO_UPDATE_CHECK=1` skip the check. Do not approve the update during a verification-only audit.
- For SSH targets, prefer the user's existing keys/agent and require existing strict host-key trust; new hosts should first be connected once with normal OpenSSH so the user verifies the fingerprint. Password mode is optional, uses `sshpass` only on the controller, and must never write the password to disk, shell history, logs, or the remote copy.
- Cluster/multi-host apply mutates every green-lit target. Verify the exact host list, whether `include-local` is enabled, and any `--ssh-via` relay before approval; a green preflight is not hardware validation. The reviewed TUI host list is frozen for apply; failed applies roll back completed peers best-effort, but incomplete rollback still requires the printed manual recovery commands.
- Do not install extra software on the controller or target without explaining it. Password SSH may require `sshpass` on the controller only.
- Do not bypass sudo, firmware, secure-boot, enterprise, or OEM safety controls.
- Stop and report if the repository contents differ from this file, the README, or the behavior you audited.

For PCIe RTX systems, PCIe power limits and graphics clock ceilings apply immediately and persist through managed systemd units until reset; persistent units use stable GPU UUID selectors when the driver exposes them. Power values above the board default require explicit `--force` because they can increase heat and power. Kernel PCI `resourceN_resize`/`resource` files are read-only diagnostics; never write resize values automatically because drivers may need unbinding and peer devices removal. Treat datatype selection, batching/concurrency, speculative decoding, NUMA affinity, allocator environment variables, driver upgrades, ReBAR/vBIOS changes, kernel-module unlocks, undervolt/overclock offsets, persistent memory-clock locking, memory overclocking, fan-speed policies, PCIe ASPM/boot flags, GSP firmware changes, and IOMMU weakening as advisory-only or prohibited; the utility must not automate them.

For Apple Silicon, `macgpu` is immediate-only and must leave safe memory headroom; do not add persistence hacks, weaken SIP, patch kernels, or force runtime/model choices. `macpower` is charger-only and must preserve battery policy and the recorded rollback value. `macheadless` is optional rather than a default recommendation, must use only vendor `pmset` capabilities, must leave battery policy unchanged, must not enable SSH/Remote Login, claim a true GUI-free macOS headless mode, or claim memory savings, and must record and restore exact sleep/network-wake/power-return values. For AMD Radeon/Ryzen systems, `amdpower` is explicit-only, immediate, hardware-specific, and thermally significant; it requires positive integrated-memory topology unless the user deliberately uses `--force`. `amdpowercap` is explicit-only, immediate, bounded by driver/vBIOS limits, and must never exceed the factory default cap. `amdmem` is explicit-only, writes managed TTM modprobe configuration, can regenerate initramfs, requires reboot, increases memory-pressure risk, must never overwrite user-owned TTM configuration, and must refuse mixed discrete/integrated or unreported AMD display topologies because TTM `pages_limit` is global, and must refuse kernels without established RDNA3.5 support unless `--force` is explicit. Do not automate AMD undervolting, OverDrive/`pp_od_clk_voltage`, `ppfeaturemask` unlocking, fan control, global ROCm/HIP/RADV variables, BIOS memory carve-out changes, driver upgrades, or universal clock/power presets. `linuxpower` is explicit-only, must rollback the recorded power-profiles-daemon profile, is refused on Omarchy, and is refused when active TuneD, auto-cpufreq, or TLP services already own power policy. Coordinate with an active LACT daemon rather than fighting its AMD GPU ownership. For Omarchy, do not replace or race power-profiles-daemon; point users to native `omarchy powerprofiles` commands. Intel `intelpowercap` is explicit-only, immediate, validation-limited, and may write only positive xe `power1_max` values no greater than `power1_rated_max`; `0` is deliberately unsupported because it disables the protection limit. It must record and restore exact microWatt values. Do not automate xe/i915 force-probe flags, firmware changes, fan control, or runtime selection. zram/zswap/swappiness and NUMA topology are read-only diagnostics/advice; do not add harness/runtime-specific presets or generated service pinning without explicit user approval.

If the user only asked for verification, stop after the report. Do not install or apply anything.
