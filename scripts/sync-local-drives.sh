#!/usr/bin/env bash
set -euo pipefail

# Populate ~/Drives with symlinks to all mounted local & encrypted drives
# so opening "This PC — Drives" in Files shows EVERY drive (local + cloud + sync).

DRIVES_ROOT="${DRIVES_ROOT:-$HOME/Drives}"
mkdir -p "$DRIVES_ROOT"

link_drive() {
    local target="$1"
    local name="$2"
    local dest="$DRIVES_ROOT/$name"
    if [[ -d "$target" ]]; then
        ln -sfn "$target" "$dest"
        echo "  Linked: $name -> $target"
    fi
}

link_drive "/" "System Root (Ubuntu)"
link_drive "/mnt/sda1" "OSCai (512GB SSD)"
link_drive "/mnt/6428FB6828FB381E" "Windows 1TB NVMe"
link_drive "/mnt/ata-Apacer_AS340_240GB_E3090400000001698-part1" "Apacer 240GB SSD"

# Auto-link any mounted VeraCrypt volumes under /media/veracrypt*
for vc in /media/veracrypt*; do
    if [[ -d "$vc" ]] && mountpoint -q "$vc" 2>/dev/null; then
        link_drive "$vc" "VeraCrypt ($(basename "$vc"))"
    fi
done
