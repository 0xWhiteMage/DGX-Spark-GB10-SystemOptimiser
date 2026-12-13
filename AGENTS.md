# Agent instructions

Use this file when a user gives you this repository and asks you to verify it before using it on a supported NVIDIA GB10/DGX Spark or RTX Linux system.

## Verification comes first

Before applying anything:

1. Read the whole repository, especially `sparktuner`, `aituner`, `install.sh`, all alias wrappers, `README.md`, `docs/v0.4-local-ai-evidence.md`, `docs/research.md`, tests, and CI workflows.
2. Inventory every state-changing command, file write, package installation, service change, sysctl/udev/systemd change, UEFI variable write, SSH operation, self-update write, and network operation.
3. Confirm the code matches the documented behavior. Look for credential collection or exfiltration, hidden network endpoints, unexpected persistence, destructive filesystem operations, obfuscated payloads, unsafe shell interpolation, and changes outside the documented paths.
4. Check the rollback claims against the actual state captured in `/var/lib/dgxgb10tweak/state.json`; call rollback best-effort, not complete.
5. Run read-only validation where possible: compile the Python file, run tests, inspect `--help`, and run `setup --dry-run --yes --allow-non-gb10` on a non-production machine. Do not treat a dry run on non-GB10 hardware as hardware validation.
6. Verify the target is a supported Linux NVIDIA GB10/DGX Spark or RTX system before any real apply. Windows is not a tuning target. Confirm PCIe RTX versus GB10 platform gating before trusting the proposed target list.

## Explain before mutation

Before applying, give the user a plain-language report containing:

- verdict: whether malicious or suspicious behavior was found;
- exactly what will change on their machine;
- which changes are persistent and which need reboot;
- benefits, trade-offs, rollback limits, and firmware caveats;
- anything not verified on physical GB10 or RTX hardware;
- the exact target machine and command you propose to run.

Do not apply changes until the user explicitly approves that exact plan.

## Safe execution rules

- Prefer `aituner setup --dry-run --yes` first and compare its plan with the audit.
- Use the TUI or explicit flags so the user can opt out of high-impact items such as headless boot and service reduction.
- Never run the firmware path unless the user separately and explicitly asks for it; firmware is not part of `setup`.
- Treat `docker` as service-disrupting and `kdump` as boot/crash-diagnostics changing; neither is part of `setup`, so do not apply them without explicit user approval.
- Treat `thp`, `oom`, `driver`, `cppc`, PCIe `power`, and PCIe clock locking as experimental validation-limited targets (`driver`/`cppc` also regenerate initramfs and require reboot) and `protect` as service-resource-policy changing; none is part of default `setup`, so do not apply them without explicit user approval.
- Interactive setup may contact only the official GitHub repository over HTTPS (`git ls-remote` and raw file download) to compare the installed build with `main`; it must not update without explicit user approval. `--yes`, dry runs, `--no-update-check`, and `SPARKTUNER_NO_UPDATE_CHECK=1` skip the check. Do not approve the update during a verification-only audit.
- For SSH targets, prefer the user's existing keys/agent. Password mode is optional, uses `sshpass` only on the controller, and must never write the password to disk, shell history, logs, or the remote copy.
- Cluster/multi-host apply mutates every green-lit target. Verify the exact host list, whether `include-local` is enabled, and any `--ssh-via` relay before approval; a green preflight is not hardware validation.
- Do not install extra software on the controller or target without explaining it. Password SSH may require `sshpass` on the controller only.
- Do not bypass sudo, firmware, secure-boot, enterprise, or OEM safety controls.
- Stop and report if the repository contents differ from this file, the README, or the behavior you audited.

For PCIe RTX systems, treat datatype selection, batching/concurrency, speculative decoding, NUMA affinity, allocator environment variables, driver upgrades, ReBAR/vBIOS changes, kernel-module unlocks, undervolt/overclock offsets, persistent memory-clock locking, memory overclocking, fan-speed policies, PCIe ASPM/boot flags, GSP firmware changes, and IOMMU weakening as advisory-only or prohibited; the utility must not automate them.

If the user only asked for verification, stop after the report. Do not install or apply anything.
