#!/bin/bash
# Author: Banh Vinh (@apacheservices68)
# 12262026 Adds Mini LosslessCut, with its icon, to the applications menu of this user. No root needed.
# 12262026 Run it again after moving the folder. `--remove` takes the entry out again.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
ENTRY="$DATA/applications/minilossless.desktop"
ICON="$DATA/icons/hicolor/512x512/apps/minilossless.png"

if [ "$1" = "--remove" ]; then
  rm -f "$ENTRY" "$ICON"
  echo "Removed from the applications menu."
  exit 0
fi

if [ ! -x "$HERE/minilossless" ]; then
  echo "minilossless was not found next to this script." >&2
  exit 1
fi
PICTURE="$HERE/_internal/assets/icons/app.png"
mkdir -p "$(dirname "$ENTRY")" "$(dirname "$ICON")"
cp "$PICTURE" "$ICON"
# 12262026 Exec is quoted for folders with spaces; \ " ` $ are escaped and % is doubled, as the desktop entry format asks
PROGRAM="$(printf '%s' "$HERE/minilossless" | sed -e 's/[\\"`$]/\\\\&/g' -e 's/%/%%/g')"
cat > "$ENTRY" <<ENTRY_END
[Desktop Entry]
Type=Application
Name=Mini LosslessCut
Comment=Cut, merge and edit videos without losing quality
Exec="$PROGRAM"
Icon=minilossless
Terminal=false
Categories=AudioVideo;Video;AudioVideoEditing;
StartupWMClass=minilossless
ENTRY_END
command -v update-desktop-database >/dev/null && update-desktop-database "$DATA/applications" 2>/dev/null || true
command -v gtk-update-icon-cache >/dev/null && gtk-update-icon-cache -q -t "$DATA/icons/hicolor" 2>/dev/null || true
echo "Mini LosslessCut is in the applications menu now."
