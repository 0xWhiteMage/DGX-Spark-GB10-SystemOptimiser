# Privacy

Local AI System Optimiser is a local command-line utility. It does not collect analytics, telemetry, crash reports, usage metrics, or user profiles, and it does not upload local system data to the author.

## Network access

Network access happens only for the task the user starts. Local preflight/doctor checks read OS, firmware, fan, memory, NVIDIA/AMD GPU inventory/capability, Apple power/memory state, PCIe link state, ConnectX, and passive neighbour information already exposed by the machine; they do not transmit that information anywhere:

- GitHub is contacted for the interactive update check and for an approved update download. This check is skipped for noninteractive `--yes` runs and dry runs, and can be disabled with `--no-update-check` or `SYSTEMOPTIMISER_NO_UPDATE_CHECK=1` (legacy `SPARKTUNER_NO_UPDATE_CHECK=1` is also honoured).
- SSH is used for hosts explicitly selected or entered by the user. Cluster discovery additionally probes positively identified local-AI candidates already present in the user's SSH config/known_hosts with strict host-key checking; it does not scan arbitrary networks or accept new host keys. All manual, relay, discovery, and mutation SSH paths require existing host-key trust. Multi-host mode probes all selected targets before mutation. Optional relay mode uses standard OpenSSH ProxyJump through a user-selected bastion; it does not install an agent on that relay.
- Ubuntu, NVIDIA, and firmware infrastructure may be contacted by the operating system's package or firmware tools when the corresponding optimisation is explicitly applied.

Those services see the normal network metadata required to make the connection, such as the connecting IP address. The utility does not add tracking parameters or a separate analytics endpoint.

## Credentials

OpenSSH keys and agents remain under OpenSSH's control. If a password is entered for SSH, it is passed transiently to `sshpass` through its environment and is not written to rollback state, install metadata, logs, or the remote payload. When streaming remote sudo output is required, the SSH password may be sent to the remote sudo prompt during that invocation. If a separate remote sudo password is entered, it receives the same transient treatment and is not written to disk, shell history, logs, rollback state, install metadata, or the remote payload.

## Local state

Rollback and update metadata are stored locally under `/var/lib/dgxgb10tweak` on Linux or `/var/db/systemoptimiser` on macOS with restrictive permissions where the platform permits it. This state records system values needed for undo operations, snapshots of managed configuration files, and the installed Git revision; those snapshots can include local service or network configuration details. It does not store SSH passwords. It is retained until the user runs `undo`, applies another optimisation that refreshes it, or deletes it manually.

Benchmark evidence is stored separately in `benchmarks.json` in the same directory when a benchmark runs with sufficient permission. It records measurement timestamps, an internal report identifier, memory-copy/tokens-per-second values, hardware telemetry such as temperature/power/utilisation/memory headroom/GPU memory use, target names, and a shortened SHA-256 hash of any user-supplied benchmark command. It does not store the benchmark command itself; users should still avoid embedding secrets in that command because it is executed locally by the shell and may be visible in process lists while running. The file is local-only, is not uploaded, and can be deleted manually without affecting rollback state. It is intentionally world-readable where filesystem permissions permit so the read-only `doctor` command can review evidence without sudo; rollback state and install metadata remain owner-only.

## Uploads and retention

The utility has no server-side upload surface and no author-operated data store. There is therefore no remote retention period to configure. Local rollback state remains on the machine until the user removes or replaces it as described above.

Contact: [mage@kearugalabs.com](mailto:mage@kearugalabs.com)
