# DGX Spark / GB10 System Tweaks

A small, dependency-free Python utility for NVIDIA DGX Spark and other GB10 systems. It packages the community day-one tuning steps into an idempotent CLI with dry-run output, platform checks, persistent systemd/udev configuration, status reporting, and best-effort rollback.

This is community tooling, not an NVIDIA-supported product. Read [docs/research.md](docs/research.md) before applying changes; several tweaks are based on recent community measurements rather than NVIDIA documentation.

## Quick start

```bash
git clone https://github.com/0xWhiteMage/DGX-Spark-GB10-SystemTweaks.git
cd DGX-Spark-GB10-SystemTweaks

# Inspect exactly what would happen. Nothing is written.
./dgxgb10tweak apply recommended --dry-run --yes

# Install the command, then apply the conservative profile.
sudo ./install.sh
sudo dgxgb10tweak apply recommended --yes

# Verify.
dgxgb10tweak status
```

`recommended` includes only the low-impact baseline:

| Tweak | Effect |
| --- | --- |
| `time-sync` | Installs chrony, disables `rtcsync`, and stops `systemd-timesyncd` so the kernel does not periodically write the EFI RTC. |
| `gpu-clock-cap` | Applies `nvidia-smi -lgc 0,2200` immediately and persists it with a systemd unit. |
| `readahead` | Sets 8192 KiB read-ahead on the root disk and persists it with a udev rule. |
| `earlyoom` | Installs earlyoom with SIGTERM at 5% available memory and SIGKILL at 3%, with swap ignored. |

It deliberately excludes firmware updates, headless boot, and service disabling because those have operational trade-offs.

## Headless systems

```bash
sudo dgxgb10tweak apply headless --yes
sudo reboot
```

The `headless` profile adds:

- `headless`: boot to `multi-user.target`; desktop packages remain installed but GNOME does not start.
- `idle-services`: disables Bluetooth, CUPS, cups-browsed, and snapd services/sockets when present.

DGX Dashboard is **not** disabled by default because NVIDIA recommends it as the primary DGX Spark update path. If you deliberately manage updates manually, disable it too:

```bash
sudo dgxgb10tweak apply idle-services --yes --include-dashboard
```

Do not purge the Ubuntu desktop packages as a substitute for headless boot. Community testing found that dependency cascades can remove Spark platform packages; see the research notes.

## Firmware and OS updates

For a DGX Spark Founders Edition, NVIDIA's manual update path is:

```bash
sudo apt update
sudo apt dist-upgrade
sudo fwupdmgr refresh
sudo fwupdmgr upgrade
sudo reboot
```

The utility exposes only the firmware portion:

```bash
sudo dgxgb10tweak firmware
```

Prefer DGX Dashboard when it is available and appropriate. Partner GB10 systems (ASUS Ascent GX10 and others) may use different firmware channels. Firmware is never included in `recommended`, `headless`, or `all`, and cannot be rolled back by this utility.

## Cache and memory maintenance

Before loading a very large model, request a one-time cache drop and memory compaction:

```bash
sudo dgxgb10tweak maintain
```

This performs the equivalent of:

```bash
sync
echo 3 > /proc/sys/vm/drop_caches
echo 1 > /proc/sys/vm/compact_memory
```

It can stall the host while compaction runs and is intentionally not installed as a recurring timer. Dropping caches also makes the next reads slower until the cache warms again.

## Customization

```bash
# Use a lower cap for power/thermal efficiency, at a higher prefill cost.
sudo dgxgb10tweak apply gpu-clock-cap --yes --gpu-max-mhz 2000

# Select a disk explicitly (check `lsblk` first).
sudo dgxgb10tweak apply readahead --yes --readahead-device nvme0n1 --readahead-kb 8192

# Apply individual tweaks.
sudo dgxgb10tweak apply time-sync earlyoom --yes
```

Useful verification commands:

```bash
chronyc tracking | grep 'Leap status'   # expect Normal after NTP sync
nvidia-smi                              # inspect clocks, temperature, and power
lsblk                                   # identify model-storage disks
systemctl list-dependencies multi-user.target
```

## Rollback

```bash
sudo dgxgb10tweak revert all
```

or selectively:

```bash
sudo dgxgb10tweak revert gpu-clock-cap readahead headless
```

Rollback is best-effort. The utility records first-observed values in `/var/lib/dgxgb10tweak/state.json`, removes its own systemd/udev files, resets the GPU clock lock, and restores prior service states where possible. Apt packages installed by the utility are intentionally left installed because removing them can cascade into unrelated dependencies. In particular, time-sync rollback restores the pre-existing chrony configuration but does not reinstall `systemd-timesyncd` if the chrony package transaction removed it. Firmware updates cannot be rolled back here.

If the machine is already in the GB10 low-clock/embedded-controller latched state, the chrony workaround will not clear it. Shut down, remove AC power for one to five minutes, boot, and then apply the time-sync workaround before the next write can occur.

## Non-GB10 systems

The utility refuses to apply changes unless it detects GB10/DGX Spark-like hardware. For lab testing on another Linux machine, inspect the plan with:

```bash
./dgxgb10tweak apply recommended --dry-run --yes --allow-non-gb10
```

Do not use that override to tune production non-GB10 hardware without understanding each command.

## What this utility intentionally does not do

- It does not remove the desktop or large package sets.
- It does not mask update-related infrastructure such as fwupd.
- It does not autotune clocks by benchmarking your workload.
- It does not implement a full unified-memory watchdog. earlyoom is useful but imperfect on GB10 because NVIDIA driver allocations can distort `MemAvailable`; see the research notes before relying on it.
- It does not change model-runtime flags. Depending on engine and version, mmap-free loading such as llama.cpp `--no-mmap` or vLLM eager safetensors loading may matter more than read-ahead, but those flags have memory-use trade-offs and belong in the workload configuration.

## Development

No dependencies beyond Python 3.10+ and the target system tools.

```bash
python3 -m py_compile dgxgb10tweak
python3 -m unittest discover -s tests -v
```

The detailed evidence, caveats, and source links are in [docs/research.md](docs/research.md).
