#!/usr/bin/env bash
set -euo pipefail

RULE_DEST="/etc/udev/rules.d/70-logitech-g560.rules"
DESKTOP_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
DESKTOP_FILE="$DESKTOP_DIR/g560-gui.desktop"
ICON_FILE="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/256x256/apps/g560-gui.png"
AUTOSTART_FILE="${XDG_CONFIG_HOME:-$HOME/.config}/autostart/g560-gui.desktop"

rm -f "$DESKTOP_FILE" "$ICON_FILE" "$AUTOSTART_FILE"
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$DESKTOP_DIR" >/dev/null 2>&1 || true
fi

if command -v uv >/dev/null 2>&1; then
    uv tool uninstall logitech-g560-gui >/dev/null 2>&1 || true
fi

if [[ -f "$RULE_DEST" ]]; then
    echo "Removing udev rule from $RULE_DEST (sudo required)..."
    sudo rm -f "$RULE_DEST"
    sudo udevadm control --reload-rules
fi

echo "Uninstalled Logitech G560 Lights. Your config in ${XDG_CONFIG_HOME:-$HOME/.config}/g560-gui was kept."
