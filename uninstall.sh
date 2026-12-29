#!/usr/bin/env bash
set -e

APPS_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
AUTOSTART_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/autostart"
HICOLOR_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor"

rm -f "$APPS_DIR/ibadat.desktop" "$AUTOSTART_DIR/ibadat.desktop"
for size in 24 32 48 64 128 256 512; do
  rm -f "$HICOLOR_DIR/${size}x${size}/apps/ibadat.png"
done

command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$APPS_DIR" >/dev/null 2>&1 || true
command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -f -t "$HICOLOR_DIR" >/dev/null 2>&1 || true

echo "✓ Removed Ibadat desktop shortcut, autostart entry, and installed icons."
echo "  (Your app data in ~/.local/share/ibadat and this folder were kept safe.)"
