# Blissira Drive Bay

Mount **Google Drive**, **Dropbox**, and your local **Syncthing (`Sync`)** folder as native sidebar drives in Ubuntu / GNOME Files (Nautilus)—sitting right alongside your physical NVMe/SSD drives, with **zero `sudo` required**, SSD-offloaded VFS caching, and live **Green / Yellow / Red** sync status telemetry.

Part of the open-source **Blissira AIOS** toolkit (`github.com/BlissiraHQ`).

---

## Features
- **Native Sidebar Drives (Zero `sudo`):** Mounts into `~/Drives/{Google Drive, Dropbox, Sync}` using user-space `rclone mount` + `systemd --user` services so GNOME/GVFS displays each one as a first-class Drive in Nautilus.
- **Root-Drive Safe Caching:** Automatically places `rclone` VFS caches on a configurable secondary drive (e.g., `/mnt/sda1/.cache/blissira-rclone`) so cloud mounts never fill `/`.
- **Live Sync Telemetry Daemon (`blissira-drive-status`):** Polls **Syncthing**, **Google Drive (`rclone --rc`)**, and **Dropbox (`rclone --rc`)** every 5 seconds, writing live status (`synced` / `syncing` / `error`), percentage, transfer speed, and **ETA** to `~/.cache/blissira-drive-bay/status.json`.
- **Dynamic Green / Yellow / Red Volume Icons:** Installs custom GTK4-compatible SVG icons (using `success` / `warning` / `error` semantic colors) that reflect each drive's live sync health.
- **1-Command Reinstall:** Clone and run `./install.sh` on any fresh Ubuntu machine.

---

## Quick Start

```bash
git clone https://github.com/BlissiraHQ/blissira-drive-bay.git
cd blissira-drive-bay
./install.sh
```

### Connect Google Drive & Dropbox (2-Click Browser OAuth)
```bash
./auth-cloud.sh
```
This opens your browser once for Google Drive (`gdrive:`) and once for Dropbox (`dropbox:`), then automatically enables and starts both `systemd --user` drive mounts.

---

## Services & Ports

| Drive | Mount Point | Systemd User Unit | Telemetry Source |
| --- | --- | --- | --- |
| **Sync (AGENTICA)** | `~/Drives/Sync` | `blissira-drive-sync.service` | Syncthing API (`127.0.0.1:8384`) |
| **Google Drive** | `~/Drives/Google Drive` | `blissira-drive-gdrive.service` | rclone RC (`127.0.0.1:5572`) |
| **Dropbox** | `~/Drives/Dropbox` | `blissira-drive-dropbox.service` | rclone RC (`127.0.0.1:5573`) |
| **Status Monitor** | — | `blissira-drive-status.service` | Writes `~/.cache/blissira-drive-bay/status.json` |

## Useful Commands
```bash
# Check live sync status & ETAs
~/.local/bin/blissira-drive-status --once

# Check mount services
systemctl --user status blissira-drive-sync blissira-drive-gdrive blissira-drive-dropbox blissira-drive-status
```

## License
MIT
