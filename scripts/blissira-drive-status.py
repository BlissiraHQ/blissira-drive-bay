#!/usr/bin/env python3
"""Live sync status daemon & telemetry provider for Blissira Drive Bay.

Polls Syncthing and rclone RC endpoints (Google Drive, Dropbox), computes
status (synced / syncing / error), sync percentage, transfer rate, and ETA,
writes JSON to ~/.cache/blissira-drive-bay/status.json, and updates active
drive status icon symlinks.
"""

import argparse
import json
import os
import subprocess
import time
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

CACHE_DIR = Path.home() / ".cache" / "blissira-drive-bay"
STATUS_FILE = CACHE_DIR / "status.json"
ICON_DIR = Path.home() / ".local" / "share" / "icons" / "hicolor" / "scalable" / "devices"
CONFIG_FILE = Path.home() / ".config" / "blissira-drive-bay" / "config.env"


def load_config() -> dict:
    cfg = {
        "SYNC_SOURCE_DIR": str(Path.home() / "Sync"),
        "DRIVES_ROOT": str(Path.home() / "Drives"),
        "SYNCTHING_FOLDER_ID": "default",
    }
    if CONFIG_FILE.exists():
        for line in CONFIG_FILE.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            cfg[k.strip()] = os.path.expandvars(v.strip().strip('"').strip("'"))
    return cfg


def fmt_eta(seconds) -> str | None:
    if seconds is None or seconds < 0:
        return None
    s = int(seconds)
    if s < 60:
        return f"0:{s:02d}"
    m, s = divmod(s, 60)
    if m < 60:
        return f"{m}:{s:02d}"
    h, m = divmod(m, 60)
    return f"{h}:{m:02d}:{s:02d}"


def is_mounted(path: str) -> bool:
    try:
        real = os.path.realpath(path)
        with open("/proc/mounts") as f:
            for line in f:
                parts = line.split()
                if len(parts) >= 2:
                    mnt = parts[1].replace("\\040", " ")
                    if mnt == path or mnt == real:
                        return True
    except Exception:
        pass
    return False


def get_syncthing_api_info() -> tuple[str, str] | None:
    for p in (
        Path.home() / ".local/state/syncthing/config.xml",
        Path.home() / ".config/syncthing/config.xml",
    ):
        if p.exists():
            try:
                root = ET.parse(p).getroot()
                gui = root.find("gui")
                if gui is not None:
                    addr = (gui.findtext("address") or "127.0.0.1:8384").strip()
                    key = (gui.findtext("apikey") or "").strip()
                    if key:
                        if not addr.startswith("http"):
                            addr = f"http://{addr}"
                        return addr, key
            except Exception:
                continue
    return None


def st_get(base_url: str, apikey: str, path: str) -> dict:
    req = urllib.request.Request(f"{base_url}{path}", headers={"X-API-Key": apikey})
    with urllib.request.urlopen(req, timeout=3) as resp:
        return json.loads(resp.read().decode())


def check_syncthing(cfg: dict, prev_state: dict) -> dict:
    mnt = os.path.join(cfg["DRIVES_ROOT"], "Sync")
    folder_id = cfg.get("SYNCTHING_FOLDER_ID", "default")
    mounted = is_mounted(mnt)
    info = get_syncthing_api_info()
    result = {
        "id": "sync",
        "name": "Sync (AGENTICA)",
        "mount_point": mnt,
        "source_path": cfg["SYNC_SOURCE_DIR"],
        "mounted": mounted,
        "status": "error",
        "percent": 0.0,
        "speed_bps": 0.0,
        "eta_seconds": None,
        "eta_text": None,
        "detail": "",
        "peers_connected": 0,
    }
    if not info:
        result["detail"] = "Syncthing config not found"
        return result

    base_url, apikey = info
    try:
        db = st_get(base_url, apikey, f"/rest/db/status?folder={folder_id}")
        conns = st_get(base_url, apikey, "/rest/system/connections").get("connections", {})
        connected_peers = [did for did, c in conns.items() if c.get("connected")]
        result["peers_connected"] = len(connected_peers)

        local_errors = db.get("errors", 0) + db.get("pullErrors", 0)
        if db.get("error") or local_errors > 0:
            result["status"] = "error"
            result["detail"] = db.get("error") or f"{local_errors} sync error(s)"
            return result

        # Combine local need + remote peer need so both upload and download show accurate %
        global_bytes = int(db.get("globalBytes", 0))
        local_need_bytes = int(db.get("needBytes", 0))
        min_comp = (
            100.0 * max(0, global_bytes - local_need_bytes) / global_bytes
            if (global_bytes > 0 and local_need_bytes > 0)
            else 100.0
        )
        total_need_bytes = local_need_bytes
        total_need_items = int(db.get("needTotalItems", 0))

        for did in connected_peers:
            try:
                comp = st_get(base_url, apikey, f"/rest/db/completion?folder={folder_id}&device={did}")
                pct = float(comp.get("completion", 100.0))
                if pct < min_comp:
                    min_comp = pct
                total_need_bytes = max(total_need_bytes, int(comp.get("needBytes", 0)))
                total_need_items = max(total_need_items, int(comp.get("needItems", 0)))
            except Exception:
                pass

        # Estimate speed & ETA from delta in need_bytes or connection bytes
        now = time.time()
        total_bytes_moved = sum(
            int(c.get("inBytesTotal", 0)) + int(c.get("outBytesTotal", 0))
            for c in conns.values()
            if c.get("connected")
        )
        speed_bps = 0.0
        prev = prev_state.get("sync", {})
        if prev.get("ts") and now > prev["ts"]:
            dt = now - prev["ts"]
            db_moved = total_bytes_moved - prev.get("bytes_moved", total_bytes_moved)
            if db_moved > 0 and dt > 0:
                speed_bps = db_moved / dt
        prev_state["sync"] = {"ts": now, "bytes_moved": total_bytes_moved}

        result["percent"] = round(min_comp, 1)
        result["speed_bps"] = round(speed_bps, 1)

        if not mounted:
            result["status"] = "error"
            result["detail"] = "Drive mount inactive"
        elif total_need_items > 0 or min_comp < 99.95 or db.get("state") in ("syncing", "scanning", "sync-preparing"):
            result["status"] = "syncing"
            eta_s = (total_need_bytes / speed_bps) if (speed_bps > 100 and total_need_bytes > 0) else None
            result["eta_seconds"] = int(eta_s) if eta_s is not None else None
            result["eta_text"] = fmt_eta(eta_s)
            gb_left = total_need_bytes / (1024**3)
            result["detail"] = f"{total_need_items} items ({gb_left:.2f} GB left)"
        elif len(connected_peers) == 0:
            result["status"] = "syncing"
            result["percent"] = 100.0
            result["detail"] = "Up to date locally (peer offline)"
        else:
            result["status"] = "synced"
            result["percent"] = 100.0
            result["detail"] = f"Synced with {len(connected_peers)} device(s)"
    except Exception as e:
        result["status"] = "error"
        result["detail"] = f"Syncthing unreachable: {e}"
    return result


def check_rclone(kind: str, name: str, mnt: str, rc_port: int) -> dict:
    mounted = is_mounted(mnt)
    result = {
        "id": kind,
        "name": name,
        "mount_point": mnt,
        "mounted": mounted,
        "status": "error",
        "percent": 0.0,
        "speed_bps": 0.0,
        "eta_seconds": None,
        "eta_text": None,
        "detail": "",
    }
    if not mounted:
        result["status"] = "error"
        result["detail"] = "Not mounted (run ./auth-cloud.sh if not authorized)"
        return result

    try:
        req = urllib.request.Request(f"http://127.0.0.1:{rc_port}/core/stats", data=b"{}", method="POST")
        with urllib.request.urlopen(req, timeout=2) as resp:
            stats = json.loads(resp.read().decode())

        errors = int(stats.get("errors", 0))
        transferring = stats.get("transferring") or []
        speed = float(stats.get("speed", 0.0))
        eta = stats.get("eta")

        if errors > 0:
            result["status"] = "error"
            result["detail"] = stats.get("lastError") or f"{errors} rclone error(s)"
        elif transferring:
            total_b = sum(int(t.get("size", 0)) for t in transferring)
            done_b = sum(int(t.get("bytes", 0)) for t in transferring)
            pct = (100.0 * done_b / total_b) if total_b > 0 else 50.0
            result["status"] = "syncing"
            result["percent"] = round(pct, 1)
            result["speed_bps"] = round(speed, 1)
            result["eta_seconds"] = int(eta) if eta is not None else None
            result["eta_text"] = fmt_eta(eta)
            result["detail"] = f"Transferring {len(transferring)} file(s)"
        else:
            result["status"] = "synced"
            result["percent"] = 100.0
            result["detail"] = "Cloud drive ready"
    except Exception:
        # Mounted even if RC temporarily unavailable
        result["status"] = "synced"
        result["percent"] = 100.0
        result["detail"] = "Mounted (RC stats unavailable)"
    return result


def update_icons(statuses: dict, last_icons: dict) -> None:
    changed = False
    for kind, st in statuses.items():
        if last_icons.get(kind) == st:
            continue
        for suffix in ("", "-symbolic"):
            active = ICON_DIR / f"blissira-drive-{kind}{suffix}.svg"
            target = f"blissira-drive-{kind}-{st}{suffix}.svg"
            if (ICON_DIR / target).exists():
                if active.is_symlink() or active.exists():
                    active.unlink()
                active.symlink_to(target)
                changed = True
        last_icons[kind] = st
    if changed:
        subprocess.run(
            ["gtk-update-icon-cache", "-f", "-t", str(Path.home() / ".local/share/icons/hicolor")],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )


def poll_once(cfg: dict, prev_state: dict, last_icons: dict) -> dict:
    drives_root = cfg["DRIVES_ROOT"]
    drives = {
        "sync": check_syncthing(cfg, prev_state),
        "gdrive": check_rclone("gdrive", "Google Drive", os.path.join(drives_root, "Google Drive"), 5572),
        "dropbox": check_rclone("dropbox", "Dropbox", os.path.join(drives_root, "Dropbox"), 5573),
    }
    payload = {"updated_at": int(time.time()), "drives": drives}
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    tmp = STATUS_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, indent=2))
    tmp.replace(STATUS_FILE)
    update_icons({k: v["status"] for k, v in drives.items()}, last_icons)
    return payload


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true", help="Poll once, print JSON, and exit")
    parser.add_argument("--interval", type=float, default=5.0, help="Poll interval in seconds")
    args = parser.parse_args()

    cfg = load_config()
    prev_state: dict = {}
    last_icons: dict = {}

    if args.once:
        data = poll_once(cfg, prev_state, last_icons)
        print(json.dumps(data, indent=2))
        return

    while True:
        try:
            poll_once(cfg, prev_state, last_icons)
        except Exception as e:
            print(f"[blissira-drive-status] error: {e}", flush=True)
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
