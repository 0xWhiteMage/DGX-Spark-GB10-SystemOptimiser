# DGX Spark / GB10 System Optimiser

**by thewhitemage.** · Version 0.1

[X / @0xWhiteMage](https://x.com/0xWhiteMage) · [KearugaLabs](https://kearugalabs.com) · [mage@kearugalabs.com](mailto:mage@kearugalabs.com)

[![CI](https://github.com/0xWhiteMage/DGX-Spark-GB10-SystemOptimiser/actions/workflows/test.yml/badge.svg)](https://github.com/0xWhiteMage/DGX-Spark-GB10-SystemOptimiser/actions/workflows/test.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python stdlib](https://img.shields.io/badge/python-stdlib%20only-informational.svg)](sparktuner)

`sparktuner` is a small, dependency-free Python utility for NVIDIA DGX Spark and other GB10 systems. It applies the community day-one tuning recommendations in one shot, keeps them across reboots, and lets you customize or roll back each piece.

Community tooling, not an NVIDIA-supported product. Read the table before running it; `setup` is intentionally server-oriented.

<p align="center">
  <img src="docs/screenshots/tui-setup.png" width="88%" alt="centered guided TUI with whitemage terminal art">
</p>
<p align="center">
  <sub>One centered modern scene: simple monochrome text header with version, transparent-background White Mage terminal art, SSH target selection, recommendations, baseline, trade-offs, and keys.</sub>
</p>
<p align="center">
  <img src="docs/screenshots/tui-usage.gif" width="88%" alt="recorded sparktuner TUI usage">
</p>
<p align="center">
  <sub>Recorded usage: tune values, navigate recommendations, adjust service mode, and preview a dry run.</sub>
</p>
<details>
<summary>Compact 80×24 layout</summary>
<p align="center">
  <img src="docs/screenshots/tui-compact.png" width="82%" alt="compact guided TUI layout">
</p>
</details>

## Install

```bash
git clone https://github.com/0xWhiteMage/DGX-Spark-GB10-SystemOptimiser.git
cd DGX-Spark-GB10-SystemOptimiser

# See the exact plan first; nothing is written.
./sparktuner setup --dry-run --yes

# Install and open the guided tuner.
sudo ./install.sh
sudo sparktuner setup
```

On a normal terminal, `setup` opens a TUI: use ↑/↓ to move, ←/→ to tune values, space to toggle, Enter to apply, `t`/`T` to choose a target, and `q` to quit. Each recommendation shows its benefit and trade-off. The low-impact `time` and `storage` baseline is preselected automatically; high-impact choices stay explicit. The selected row explains its benefit and trade-off in place, so there is no separate splash screen or extra confirmation step.

For automation, every prompt has a flag or `--skip` equivalent:

```bash
sudo sparktuner setup --yes                              # accept recommendations
sudo sparktuner setup --yes --skip headless,services     # noninteractive customized run
```

Small or non-TUI terminals fall back to the same yes/no questions in plain text.

`sparktweak` and `dgxgb10tweak` remain as compatibility aliases, but `sparktuner` is the primary command.

## Verify with an agent first

If you do not want to install or run the executable directly, give the whole repository to your coding agent and ask it to follow [AGENTS.md](AGENTS.md). Copy this prompt:

```text
Audit https://github.com/0xWhiteMage/DGX-Spark-GB10-SystemOptimiser as a safety review before I use it on my DGX Spark/GB10. Read AGENTS.md and the whole repository. Inventory every system change and network/SSH operation, check for malicious intent or hidden behavior, compare the implementation with the documentation and rollback claims, and explain the benefits, trade-offs, reboot requirements, and risks in plain language. Run only read-only/local validation. Do not install or apply anything until I explicitly approve the exact plan.
```

The agent should stop after verification unless you explicitly approve an apply plan. This path does not require installing `sparktuner`.

## Linux and SSH targets

The machine being tuned must be Linux. Windows is not a supported tuning target; DGX Spark and GB10 systems run Linux. Remote control uses the controller machine's Python and OpenSSH client, with Linux as the validated controller platform.

```bash
# Run as your normal user so ssh uses your keys/agent, not root's.
sparktuner setup --host user@dgx-spark
sparktuner status --host user@dgx-spark

# Bare IP: checks port 22, then uses --ssh-user or your current username.
sparktuner setup --host 192.168.1.20 --ssh-user nvidia

# Optional password auth; the password is prompted hidden, never a CLI argument.
sparktuner setup --host 192.168.1.20 --ssh-user nvidia --ssh-password
```

In the TUI, `t` cycles DGX Spark/GB10 targets discovered from `~/.ssh/config` and unhashed `~/.ssh/known_hosts`; `T` lets you type a host, `user@host`, bare IP, or `local`. A bare IP is checked for SSH on port 22, then the TUI asks for the username and an optional password. Blank password uses keys/agent. Password mode requires `sshpass` on the controller only (`sudo apt install sshpass` on Ubuntu); the password is not written to disk, shell history, logs, or the remote copy.

Discovery is read-only and uses noninteractive key/agent authentication. Remote mode copies `sparktuner` to a temporary file, runs the selected apply there with `sudo`, then deletes the copy. Remote `sudo` may prompt during a real apply. SSH service detection uses the standard port 22; use `user@host` or SSH config for aliases.

## Commands

| Command | Meaning |
| --- | --- |
| `sparktuner status` | Read-only status report; add `--host user@spark` for SSH. |
| `sudo sparktuner setup` | Open the guided TUI and apply the chosen setup. |
| `sudo sparktuner apply cpu gpu` | Apply only selected tweaks. |
| `sudo sparktuner clean` | Drop caches and compact memory once. |
| `sudo sparktuner undo` | Best-effort rollback of the setup. |
| `sudo sparktuner firmware` | Refresh and apply LVFS firmware updates. |

## The reference table

| Tweak | Setup choice | Default | What it does | Customize |
| --- | --- | --- | --- | --- |
| `time` | automatic baseline | chrony, no `rtcsync` | Keeps NTP time but stops the kernel's periodic EFI RTC write associated with the GB10 clock-latch investigation. | none |
| `storage` | automatic baseline | root disk, 8192 KiB | Raises sequential read-ahead and persists it through udev. | `--disk nvme0n1 --readahead 8192` |
| `cpu` | asked | `3000` MHz, `schedutil` | Caps only Cortex-X925 P-core policies; E-cores are not capped. | `--cpu 3000 --governor schedutil` |
| `gpu` | asked | `2200` MHz | Applies `nvidia-smi -lgc 0,2200` now and at boot. | `--gpu 2000` |
| `memory` | asked | 512 MiB floor, watermark 100 | Gives kswapd a larger free-memory reserve for sudden unified-memory GPU allocations. | `--min-free-mb 512 --watermark 100` |
| `oom` | asked | 5% TERM / 3% KILL | Installs earlyoom as a last-line defense against memory-pressure hangs. | edit `/etc/default/earlyoom` after install |
| `display` | asked | `auto` | Requests UEFI display memory Auto mode; headless boots can reclaim about 1.5 GiB. Applies at next boot. | `--display auto` |
| `headless` | asked | `multi-user.target` | Boots without starting the desktop; packages remain installed. | `--keep-desktop` or `--skip headless` |
| `services` | asked | `standard` | Disables unused desktop/background services. | `--services basic\|standard\|extended`, `--keep-dashboard` |
| `firmware` | manual only | manual | Runs `fwupdmgr refresh` and `fwupdmgr upgrade`. | run `sudo sparktuner firmware` deliberately |
| `clean` | manual only | manual | Drops caches and compacts memory once before a large load. | run `sudo sparktuner clean` deliberately |

TUI value presets:

| Setting | ←/→ presets | Recommended | Top preset |
| --- | --- | --- | --- |
| CPU P-core cap | 2808 / 3000 / 3200 / 3400 / 3900 MHz | 3000 MHz | 3900 MHz |
| GPU clock cap | 1800 / 2000 / 2200 / 2400 / 2600 / 3003 MHz | 2200 MHz | 3003 MHz |
| Memory reserve | 256 / 512 / 1024 / 2048 MiB | 512 MiB | 2048 MiB |
| Display memory | Auto / 0.5 / 1 / 2 / 4 GB | Auto | 4 GB reserved |
| Service reduction | basic / standard / extended | standard | extended |

The highest CPU and GPU entries select the maximum clock ceiling exposed to the OS; firmware, power, and thermal limits still apply. The recommended entries remain the defaults because they are the balanced community points.

Service modes:

| Mode | Services disabled when installed |
| --- | --- |
| `basic` | Bluetooth, CUPS, cups-browsed, snapd |
| `standard` | `basic` plus DGX Dashboard and dashboard-admin |
| `extended` | `standard` plus avahi, ModemManager, apport, multipathd, and rsyslog |

The utility disables services; it does not mask them or purge packages. `extended` is intentionally conservative compared with the most aggressive community debloat lists.

## Common customizations

```bash
# Everything, but keep the graphical desktop and DGX Dashboard.
sudo sparktuner setup --keep-desktop --keep-dashboard

# Everything except memory watermarks and service disabling.
sudo sparktuner setup --skip memory,services

# Lower-power GPU cap, custom model disk, and explicit CPU cap.
sudo sparktuner setup --gpu 2000 --cpu 3000 --disk nvme0n1

# Apply or reapply only one thing.
sudo sparktuner apply cpu
sudo sparktuner apply gpu --gpu 1800

# Undo one thing.
sudo sparktuner undo cpu
sudo sparktuner undo display
```

Below 2808 MHz, CPU hot threads can migrate to E-cores, so the tool refuses unless you pass `--force`.

## What needs a reboot?

- `display`: UEFI consumes the request and applies it at the next boot.
- `headless`: takes effect at the next boot.
- firmware updates: follow the update instructions; usually reboot.

After setup:

```bash
sudo reboot
sparktuner status
```

## Firmware and OS updates

NVIDIA's manual DGX Spark Founders Edition path is:

```bash
sudo apt update
sudo apt dist-upgrade
sudo fwupdmgr refresh
sudo fwupdmgr upgrade
sudo reboot
```

`sudo sparktuner firmware` covers only the two `fwupdmgr` commands. Firmware is never part of `setup`, because OEM GB10 systems may use different channels and firmware rollback is outside this tool's scope. Prefer DGX Dashboard when it is your chosen update path; if you keep the dashboard disabled, update deliberately.

## Cache cleaning

Before loading a very large model:

```bash
sudo sparktuner clean
```

This performs `sync`, writes `3` to `drop_caches`, and requests memory compaction. It can stall the machine and is not a recurring timer.

## Rollback

```bash
sudo sparktuner undo          # rollback the setup set
sudo sparktuner undo gpu cpu  # selected pieces
```

Rollback is best-effort. First-observed values are recorded in `/var/lib/dgxgb10tweak/state.json` with owner-only permissions. Packages installed by apt are left installed. In particular, time rollback restores the chrony configuration but does not reinstall `systemd-timesyncd` if the chrony package transaction removed it. Firmware cannot be rolled back by this utility.

If a machine is already in the GB10 low-clock/EC latched state, the chrony tweak does not clear it. Shut down, remove AC power for one to five minutes, boot, then apply `time`.

## Important caveats

- `setup` is server-oriented and includes `headless` plus service disabling. Use `--keep-desktop` or `--skip` if that is not what you want.
- The 2200 MHz GPU default is the balanced community point. Lower caps can save more power but cost more prefill/compute time.
- The 3000 MHz CPU default is the community P-core efficiency point. E-cores are deliberately not capped.
- earlyoom is not a complete unified-memory watchdog; NVIDIA driver allocations can distort the memory accounting it uses.
- Larger read-ahead helps sequential eager/no-mmap model loads. It does not fix mmap page-fault overhead.
- Do not purge the desktop as a substitute for headless boot; package dependency cascades can remove Spark platform packages.
- Firmware/OTA updates can re-enable disabled services; run `sparktuner status` after major updates.

## Development

```bash
python3 -m py_compile sparktuner
python3 -m unittest discover -s tests -v
./sparktuner setup --dry-run --yes --allow-non-gb10
```

Evidence, measurements, exclusions, and source links: [docs/research.md](docs/research.md).
