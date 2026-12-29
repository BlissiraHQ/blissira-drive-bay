#!/usr/bin/env bash
set -euo pipefail

KIND="${1:?Usage: blissira-mount-helper <sync|gdrive|dropbox>}"
CONFIG_FILE="$HOME/.config/blissira-drive-bay/config.env"
if [[ -f "$CONFIG_FILE" ]]; then
    # shellcheck disable=SC1090
    source "$CONFIG_FILE"
fi

SYNC_SOURCE_DIR="${SYNC_SOURCE_DIR:-$HOME/Sync}"
DRIVES_ROOT="${DRIVES_ROOT:-$HOME/Drives}"
RCLONE_CACHE_ROOT="${RCLONE_CACHE_ROOT:-$HOME/.cache/blissira-rclone}"
RCLONE_VFS_MAX_SIZE="${RCLONE_VFS_MAX_SIZE:-20G}"
GDRIVE_REMOTE="${GDRIVE_REMOTE:-gdrive:}"
DROPBOX_REMOTE="${DROPBOX_REMOTE:-dropbox:}"

case "$KIND" in
    sync)
        MNT="$DRIVES_ROOT/Sync"
        mkdir -p "$MNT"
        exec /usr/bin/rclone mount ":local:$SYNC_SOURCE_DIR" "$MNT" \
            --volname "Sync (AGENTICA)" \
            --vfs-cache-mode off \
            --dir-cache-time 10s \
            --poll-interval 0 \
            --log-level NOTICE
        ;;
    gdrive)
        MNT="$DRIVES_ROOT/Google Drive"
        CACHE="$RCLONE_CACHE_ROOT/gdrive"
        mkdir -p "$MNT" "$CACHE"
        exec /usr/bin/rclone mount "$GDRIVE_REMOTE" "$MNT" \
            --volname "Google Drive" \
            --vfs-cache-mode full \
            --vfs-cache-max-size "$RCLONE_VFS_MAX_SIZE" \
            --vfs-cache-max-age 72h \
            --vfs-read-chunk-size 32M \
            --dir-cache-time 5m \
            --poll-interval 30s \
            --cache-dir "$CACHE" \
            --rc \
            --rc-addr 127.0.0.1:5572 \
            --rc-no-auth \
            --log-level NOTICE
        ;;
    dropbox)
        MNT="$DRIVES_ROOT/Dropbox"
        CACHE="$RCLONE_CACHE_ROOT/dropbox"
        mkdir -p "$MNT" "$CACHE"
        exec /usr/bin/rclone mount "$DROPBOX_REMOTE" "$MNT" \
            --volname "Dropbox" \
            --vfs-cache-mode full \
            --vfs-cache-max-size "$RCLONE_VFS_MAX_SIZE" \
            --vfs-cache-max-age 72h \
            --vfs-read-chunk-size 32M \
            --dir-cache-time 5m \
            --poll-interval 30s \
            --cache-dir "$CACHE" \
            --rc \
            --rc-addr 127.0.0.1:5573 \
            --rc-no-auth \
            --log-level NOTICE
        ;;
    *)
        echo "Unknown drive kind: $KIND" >&2
        exit 1
        ;;
esac
