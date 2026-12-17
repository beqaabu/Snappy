#!/usr/bin/env bash
# Installs Snappy for the current user. No root needed.
#   ./install.sh              install or update
#   ./install.sh --default    also open Snappy with the Print key (GNOME)
#   ./install.sh --shift      open Snappy with Shift+Print, keep GNOME's tool on Print (GNOME)
#   ./install.sh --uninstall  remove it and give the keys back
set -euo pipefail
cd "$(dirname "$0")"

ID=io.github.beqaabu.Snappy
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
APP="$DATA/snappy-screenshot"
BIN="$HOME/.local/bin/snappy-screenshot"
DESKTOP="$DATA/applications/$ID.desktop"
ICON="$DATA/icons/hicolor/512x512/apps/$ID.png"

case "${1:-}" in
  "") ;;
  --default) KEY=Print LABEL=Print ;;
  --shift) KEY='<Shift>Print' LABEL=Shift+Print ;;
  --uninstall)
    if [ -f "$APP/print-key-set" ]; then python3 gnome_shortcut.py remove; fi
    rm -rf "$APP"
    rm -f "$BIN" "$DESKTOP" "$ICON"
    echo "Snappy is removed. Your screenshots are untouched."
    exit ;;
  *) echo "Usage: $0 [--default | --shift | --uninstall]" >&2; exit 2 ;;
esac

if [ "$(uname)" != Linux ]; then echo "This installer is for Linux. On a Mac, use ../build.sh." >&2; exit 1; fi

mkdir -p "$APP" "$(dirname "$BIN")" "$(dirname "$DESKTOP")" "$(dirname "$ICON")"
if ! python3 -m venv "$APP/venv"; then
  echo "Python couldn't create a virtual environment. On Ubuntu or Debian: sudo apt install python3-venv" >&2
  exit 1
fi
echo "Installing Snappy and its text recognition (a few hundred MB the first time)..."
"$APP/venv/bin/pip" install --quiet --upgrade -r requirements.txt
rm -rf "$APP/snappy"
cp -R snappy "$APP/snappy"
cp ../docs/icon.png "$ICON"

cat > "$BIN" <<EOF
#!/bin/sh
export PYTHONPATH="$APP"
# Older desktop portals tell apps apart by their systemd scope, so run in one named after Snappy.
if systemctl --user show-environment >/dev/null 2>&1; then
  exec systemd-run --user --scope --quiet --collect --unit="app-snappy-$ID-\$\$.scope" "$APP/venv/bin/python" -m snappy "\$@"
fi
exec "$APP/venv/bin/python" -m snappy "\$@"
EOF
chmod +x "$BIN"

cat > "$DESKTOP" <<EOF
[Desktop Entry]
Type=Application
Name=Snappy
Comment=Take a screenshot or copy text from the screen
Exec="$BIN"
Icon=$ID
Categories=Utility;
Keywords=screenshot;ocr;text;scan;
StartupNotify=false
EOF

# Find missing system libraries now rather than on the first key press.
if ! PYTHONPATH="$APP" "$APP/venv/bin/python" -c 'import snappy.app, zxingcpp; from snappy import recognition; recognition.engine()'; then
  echo "Snappy is installed but can't start: see the error above. On Ubuntu or Debian, try: sudo apt install libgl1 libegl1 libglib2.0-0" >&2
  exit 1
fi

if [ "${XDG_SESSION_TYPE:-}" = wayland ]; then helper=wl-copy package=wl-clipboard; else helper=xclip package=xclip; fi
if ! command -v "$helper" >/dev/null; then echo "Recommended, for a reliable clipboard: install the $package package."; fi
if [ "${XDG_SESSION_TYPE:-}" = x11 ] && ! ldconfig -p 2>/dev/null | grep -q libxcb-cursor; then
  echo "Needed on X11: install libxcb-cursor0 (Ubuntu, Debian) or xcb-util-cursor (Fedora, Arch)."
fi

if [ -n "${KEY:-}" ]; then
  case "${XDG_CURRENT_DESKTOP:-}" in
    *GNOME*) python3 gnome_shortcut.py set "$BIN" "$KEY"; touch "$APP/print-key-set"; echo "$LABEL now opens Snappy." ;;
    *) echo "Set the $LABEL key yourself: in your desktop's keyboard settings, make it run $BIN" ;;
  esac
fi
echo "Installed. Run it with: $BIN"
