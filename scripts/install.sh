#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RULE_SRC="$REPO_ROOT/packaging/70-logitech-g560.rules"
RULE_DEST="/etc/udev/rules.d/70-logitech-g560.rules"
DESKTOP_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
ICON_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/256x256/apps"
ICON_DEST="$ICON_DIR/g560-gui.png"
DESKTOP_FILE="$DESKTOP_DIR/g560-gui.desktop"

if ! command -v uv >/dev/null 2>&1; then
    echo "Error: uv is required. Install it from https://docs.astral.sh/uv/" >&2
    exit 1
fi

echo "Installing Logitech G560 Lights with uv..."
uv tool install --force "$REPO_ROOT"

BIN_DIR="$(uv tool dir --bin 2>/dev/null || echo "${HOME}/.local/bin")"
EXEC_PATH="$BIN_DIR/g560-gui"
if [[ ! -x "$EXEC_PATH" ]]; then
    EXEC_PATH="$(command -v g560-gui || true)"
fi
if [[ -z "$EXEC_PATH" || ! -x "$EXEC_PATH" ]]; then
    echo "Error: could not find the g560-gui executable after installation." >&2
    exit 1
fi

if [[ -f "$RULE_DEST" ]] && cmp -s "$RULE_SRC" "$RULE_DEST"; then
    echo "udev rule already installed at $RULE_DEST"
else
    echo "Installing udev rule to $RULE_DEST (sudo required once)..."
    sudo install -m 0644 "$RULE_SRC" "$RULE_DEST"
    sudo udevadm control --reload-rules
    sudo udevadm trigger --subsystem-match=usb \
        --attr-match=idVendor=046d --attr-match=idProduct=0a78
    echo "udev rule installed; the G560 is now accessible without sudo."
fi

mkdir -p "$DESKTOP_DIR" "$ICON_DIR"
install -m 0644 "$REPO_ROOT/src/g560_gui/assets/icon.png" "$ICON_DEST"

cat >"$DESKTOP_FILE" <<EOF
[Desktop Entry]
Type=Application
Name=Logitech G560 Lights
Comment=Control Logitech G560 RGB lighting
Exec=$EXEC_PATH
Icon=$ICON_DEST
Terminal=false
Categories=Utility;Settings;HardwareSettings;
StartupNotify=true
EOF

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$DESKTOP_DIR" >/dev/null 2>&1 || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -q -t "${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor" 2>/dev/null || true
fi

echo
echo "Installed. Launch 'Logitech G560 Lights' from your app menu, or run:"
echo "  $EXEC_PATH"
