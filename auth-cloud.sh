#!/usr/bin/env bash
set -euo pipefail

CONFIG_FILE="$HOME/.config/blissira-drive-bay/config.env"
if [[ -f "$CONFIG_FILE" ]]; then
    # shellcheck disable=SC1090
    source "$CONFIG_FILE"
fi

GDRIVE_NAME="${GDRIVE_REMOTE:-gdrive:}"
GDRIVE_NAME="${GDRIVE_NAME%:}"
DROPBOX_NAME="${DROPBOX_REMOTE:-dropbox:}"
DROPBOX_NAME="${DROPBOX_NAME%:}"

REMOTES="$(rclone listremotes 2>/dev/null || true)"

echo "=============================================="
echo "  Blissira Drive Bay — Cloud Drive OAuth Setup"
echo "=============================================="
echo

if echo "$REMOTES" | grep -qxF "${GDRIVE_NAME}:"; then
    echo "[OK] Google Drive remote '${GDRIVE_NAME}:' is already configured."
else
    echo "[1/2] Connecting Google Drive ('${GDRIVE_NAME}:')..."
    echo "      Your browser will open for a 1-click Google sign-in."
    rclone config create "$GDRIVE_NAME" drive scope drive
fi

if echo "$REMOTES" | grep -qxF "${DROPBOX_NAME}:"; then
    echo "[OK] Dropbox remote '${DROPBOX_NAME}:' is already configured."
else
    echo
    echo "[2/2] Connecting Dropbox ('${DROPBOX_NAME}:')..."
    echo "      Your browser will open for a 1-click Dropbox sign-in."
    rclone config create "$DROPBOX_NAME" dropbox
fi

echo
echo "==> Starting cloud drive services..."
systemctl --user daemon-reload
systemctl --user enable --now blissira-drive-gdrive.service
systemctl --user enable --now blissira-drive-dropbox.service
systemctl --user restart blissira-drive-status.service || true

echo
echo "Done! Open Files (Nautilus) — Google Drive, Dropbox, and Sync are now mounted as drives."
