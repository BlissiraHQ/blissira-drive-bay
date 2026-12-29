#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONFIG_DIR="$HOME/.config/blissira-drive-bay"
CONFIG_FILE="$CONFIG_DIR/config.env"
SYSTEMD_DIR="$HOME/.config/systemd/user"
BIN_DIR="$HOME/.local/bin"
ICON_DIR="$HOME/.local/share/icons/hicolor/scalable/devices"

echo "==> Installing Blissira Drive Bay..."

mkdir -p "$CONFIG_DIR" "$SYSTEMD_DIR" "$BIN_DIR" "$ICON_DIR"
mkdir -p "$HOME/Drives/Google Drive" "$HOME/Drives/Dropbox" "$HOME/Drives/Sync"

# Pick best cache root: prefer /mnt/sda1 if writable (keeps / clean), else ~/.cache
DEFAULT_CACHE_ROOT="$HOME/.cache/blissira-rclone"
if [[ -d /mnt/sda1 && -w /mnt/sda1 ]]; then
    DEFAULT_CACHE_ROOT="/mnt/sda1/.cache/blissira-rclone"
fi

if [[ ! -f "$CONFIG_FILE" ]]; then
    cat > "$CONFIG_FILE" <<EOF
# Blissira Drive Bay Configuration
SYNC_SOURCE_DIR="$HOME/Sync"
DRIVES_ROOT="$HOME/Drives"
RCLONE_CACHE_ROOT="$DEFAULT_CACHE_ROOT"
RCLONE_VFS_MAX_SIZE="20G"
GDRIVE_REMOTE="gdrive:"
DROPBOX_REMOTE="dropbox:"
SYNCTHING_FOLDER_ID="default"
EOF
    echo "Created config: $CONFIG_FILE"
fi

# shellcheck disable=SC1090
source "$CONFIG_FILE"
mkdir -p "$RCLONE_CACHE_ROOT/gdrive" "$RCLONE_CACHE_ROOT/dropbox"

# Install status monitor daemon & icon generator
cp "$REPO_DIR/scripts/blissira-drive-status.py" "$BIN_DIR/blissira-drive-status"
chmod +x "$BIN_DIR/blissira-drive-status"
cp "$REPO_DIR/scripts/mount-helper.sh" "$BIN_DIR/blissira-mount-helper"
chmod +x "$BIN_DIR/blissira-mount-helper"
cp "$REPO_DIR/scripts/sync-local-drives.sh" "$BIN_DIR/blissira-sync-local-drives"
chmod +x "$BIN_DIR/blissira-sync-local-drives"
"$BIN_DIR/blissira-sync-local-drives"

# Generate SVG icons (synced=green, syncing=yellow, error=red)
/usr/bin/python3 "$REPO_DIR/scripts/generate_icons.py" "$ICON_DIR"
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -f -t "$HOME/.local/share/icons/hicolor" 2>/dev/null || true
fi

# Add .xdg-volume-info to Sync folder (and exclude it in .stignore so Syncthing ignores it)
if [[ -d "$SYNC_SOURCE_DIR" ]]; then
    cat > "$SYNC_SOURCE_DIR/.xdg-volume-info" <<EOF
[Volume Info]
Name=Sync (AGENTICA)
Icon=blissira-drive-sync
EOF
    STIGNORE="$SYNC_SOURCE_DIR/.stignore"
    if [[ ! -f "$STIGNORE" ]] || ! grep -qxF '.xdg-volume-info' "$STIGNORE"; then
        echo '.xdg-volume-info' >> "$STIGNORE"
    fi
fi

# Install systemd user units
for unit in "$REPO_DIR"/systemd/*.service; do
    cp "$unit" "$SYSTEMD_DIR/$(basename "$unit")"
done

systemctl --user daemon-reload

# Enable and start Sync drive + Status daemon immediately
systemctl --user enable --now blissira-drive-sync.service
systemctl --user enable --now blissira-drive-status.service

# Enable cloud mounts automatically if their rclone remotes already exist
REMOTES="$(rclone listremotes 2>/dev/null || true)"
if echo "$REMOTES" | grep -qxF "${GDRIVE_REMOTE}"; then
    systemctl --user enable --now blissira-drive-gdrive.service
    echo "Started Google Drive mount."
else
    echo "NOTE: rclone remote '${GDRIVE_REMOTE}' not configured yet. Run ./auth-cloud.sh to connect Google Drive."
fi

if echo "$REMOTES" | grep -qxF "${DROPBOX_REMOTE}"; then
    systemctl --user enable --now blissira-drive-dropbox.service
    echo "Started Dropbox mount."
else
    echo "NOTE: rclone remote '${DROPBOX_REMOTE}' not configured yet. Run ./auth-cloud.sh to connect Dropbox."
fi

echo "==> Blissira Drive Bay installation complete!"
