#!/usr/bin/env python3
"""Generate custom GTK4-friendly SVG drive icons with Green/Yellow/Red sync status dots."""

import os
import sys

# GTK4 symbolic icon CSS classes:
#   class="success" -> green
#   class="warning" -> yellow/amber
#   class="error"   -> red
STATUS_COLORS = {
    "synced": ("#22c55e", "success"),
    "syncing": ("#facc15", "warning"),
    "error": ("#ef4444", "error"),
}

BASE_SHAPES = {
    # Sync (two-arrow sync drive)
    "sync": """
  <rect x="2" y="3" width="12" height="10" rx="2" fill="none" stroke="{fg}" stroke-width="1.5"/>
  <path d="M5.5 7.5 A2.5 2.5 0 0 1 10.2 6.4 M10.5 8.5 A2.5 2.5 0 0 1 5.8 9.6" fill="none" stroke="{fg}" stroke-width="1.4" stroke-linecap="round"/>
""",
    # Google Drive (triangle / cloud drive)
    "gdrive": """
  <path d="M8 2.5 L13.2 11.2 L11.1 13.2 L4.9 13.2 L2.8 11.2 Z" fill="none" stroke="{fg}" stroke-width="1.45" stroke-linejoin="round"/>
  <path d="M5.5 8.5 L10.5 8.5" stroke="{fg}" stroke-width="1.3" stroke-linecap="round"/>
""",
    # Dropbox (diamond box)
    "dropbox": """
  <path d="M4.5 3.5 L8 5.8 L11.5 3.5 L14 5.8 L10.5 8.2 L14 10.5 L8 13.5 L2 10.5 L5.5 8.2 L2 5.8 Z" fill="none" stroke="{fg}" stroke-width="1.3" stroke-linejoin="round"/>
""",
}

def make_svg(kind: str, status: str, symbolic: bool) -> str:
    dot_hex, dot_class = STATUS_COLORS[status]
    fg = "#bebebe" if symbolic else "#e2e8f0"
    cls_attr = f' class="{dot_class}"' if symbolic else ""
    body = BASE_SHAPES[kind].format(fg=fg)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">
{body}
  <circle cx="13" cy="13" r="2.6" fill="{dot_hex}"{cls_attr} stroke="#0f172a" stroke-width="0.6"/>
</svg>
"""

def main():
    out_dir = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/.local/share/icons/hicolor/scalable/devices")
    os.makedirs(out_dir, exist_ok=True)
    for kind in BASE_SHAPES:
        for status in STATUS_COLORS:
            for symbolic in (False, True):
                suffix = "-symbolic" if symbolic else ""
                fname = f"blissira-drive-{kind}-{status}{suffix}.svg"
                with open(os.path.join(out_dir, fname), "w") as f:
                    f.write(make_svg(kind, status, symbolic))
        # Default active symlinks -> synced until status daemon updates them
        for suffix in ("", "-symbolic"):
            active = os.path.join(out_dir, f"blissira-drive-{kind}{suffix}.svg")
            target = f"blissira-drive-{kind}-synced{suffix}.svg"
            if os.path.lexists(active):
                os.remove(active)
            os.symlink(target, active)
    print(f"Generated Blissira drive icons in {out_dir}")

if __name__ == "__main__":
    main()
