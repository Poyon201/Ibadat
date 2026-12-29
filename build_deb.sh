#!/usr/bin/env bash
# ==============================================================================
# Build standalone Debian package: "ibadat 1.0.deb"
# Works on Linux Mint (Cinnamon/MATE/Xfce) and Ubuntu (22.04 / 24.04 / 26.04)
# ==============================================================================
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PKG_NAME="ibadat"
VERSION="1.0"
OUT_DEB="$APP_DIR/ibadat 1.0.deb"
STAGE="$(mktemp -d /tmp/ibadat-deb-XXXXXX)"
trap 'rm -rf "$STAGE"' EXIT

echo "→ Staging Debian package in $STAGE ..."

# 1. Directory structure
install -d -m 755 "$STAGE/DEBIAN"
install -d -m 755 "$STAGE/opt/ibadat/core"
install -d -m 755 "$STAGE/opt/ibadat/ui"
install -d -m 755 "$STAGE/opt/ibadat/assets/icons"
install -d -m 755 "$STAGE/opt/ibadat/assets/audio"
install -d -m 755 "$STAGE/usr/bin"
install -d -m 755 "$STAGE/usr/share/applications"
install -d -m 755 "$STAGE/usr/share/doc/ibadat"

# 2. Copy application code (excluding __pycache__ and .pyc)
install -m 755 "$APP_DIR/ibadat.py" "$STAGE/opt/ibadat/ibadat.py"
for f in "$APP_DIR/core/"*.py; do
  install -m 644 "$f" "$STAGE/opt/ibadat/core/$(basename "$f")"
done
for f in "$APP_DIR/ui/"*; do
  install -m 644 "$f" "$STAGE/opt/ibadat/ui/$(basename "$f")"
done

# 3. Copy icons & bundled audio (including soothing Adhan MP3 & fallback WAVs)
for f in "$APP_DIR/assets/icons/"*.png; do
  install -m 644 "$f" "$STAGE/opt/ibadat/assets/icons/$(basename "$f")"
done
for f in "$APP_DIR/assets/audio/"*; do
  [ -f "$f" ] && install -m 644 "$f" "$STAGE/opt/ibadat/assets/audio/$(basename "$f")"
done

# 4. Install multi-size system icons into /usr/share/icons/hicolor
for size in 24 32 48 64 128 256 512; do
  src="$APP_DIR/assets/icons/ibadat-${size}.png"
  if [ -f "$src" ]; then
    install -d -m 755 "$STAGE/usr/share/icons/hicolor/${size}x${size}/apps"
    install -m 644 "$src" "$STAGE/usr/share/icons/hicolor/${size}x${size}/apps/ibadat.png"
  fi
done

# 5. Documentation
[ -f "$APP_DIR/README.md" ] && install -m 644 "$APP_DIR/README.md" "$STAGE/usr/share/doc/ibadat/README.md"

# 6. Executable launcher in /usr/bin/ibadat
cat > "$STAGE/usr/bin/ibadat" <<'EOF'
#!/usr/bin/env bash
export PYTHONDONTWRITEBYTECODE=1
cd /opt/ibadat
exec /usr/bin/python3 /opt/ibadat/ibadat.py "$@"
EOF
chmod 755 "$STAGE/usr/bin/ibadat"

# 7. System-wide desktop menu shortcut
cat > "$STAGE/usr/share/applications/ibadat.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Version=1.0
Name=Ibadat
Name[bn]=ইবাদত
GenericName=Islamic Desktop App
Comment=Bangla Islamic companion: Prayer Times, Adhan, Al-Quran, Duas, Hadith & Tasbih
Comment[bn]=নামাজের সময়সূচি, আজান, আল-কুরআন, দোয়া, হাদীস ও তাসবীহ
Exec=/usr/bin/ibadat %u
Icon=ibadat
Terminal=false
Categories=Utility;
Keywords=Islam;Quran;Prayer;Namaz;Adhan;Tasbih;Hadith;Dua;Bangla;ইবাদত;নামাজ;কুরআন;
StartupNotify=true
StartupWMClass=ibadat.py
EOF
chmod 644 "$STAGE/usr/share/applications/ibadat.desktop"

# 8. Compute installed size (KiB)
INSTALLED_SIZE="$(du -sk "$STAGE/opt" "$STAGE/usr" | awk '{s+=$1} END {print s}')"

# 9. DEBIAN/control
cat > "$STAGE/DEBIAN/control" <<EOF
Package: ${PKG_NAME}
Version: ${VERSION}
Section: utils
Priority: optional
Architecture: all
Installed-Size: ${INSTALLED_SIZE}
Maintainer: Ibadat Desktop <noreply@ibadat.local>
Depends: python3 (>= 3.8), python3-gi, gir1.2-gtk-3.0, gir1.2-webkit2-4.1 | gir1.2-webkit2-4.0, gir1.2-gstreamer-1.0, gstreamer1.0-plugins-base, gstreamer1.0-plugins-good, gstreamer1.0-plugins-ugly | gstreamer1.0-libav, gir1.2-notify-0.7, gir1.2-xapp-1.0 | gir1.2-ayatanaappindicator3-0.1, python3-pil, libnotify-bin, fonts-noto-core
Recommends: gir1.2-xapp-1.0, gstreamer1.0-libav
Description: Ibadat (ইবাদত) - Bangla Islamic Desktop App for Linux Mint & Ubuntu
 A sleek, dark-themed Bengali Islamic companion desktop app featuring:
  - System tray icon & live prayer countdown in the Cinnamon panel
  - Accurate 5 daily prayer times, Sehri, Iftar & prohibited times for all
    64 districts of Bangladesh (default: Feni) via Aladhan API (Hanafi method)
  - Desktop notifications and built-in soothing Adhan audio playback
  - Complete Al-Quran (all 114 Surahs) with Arabic text, Bangla translation,
    audio streaming, and offline caching
  - Daily Masnoon Duas, Sahih Hadith in Bangla, Digital Tasbih counter,
    and 5-times daily prayer tracker with auto-start support
EOF

# 10. Maintainer scripts (postinst / prerm / postrm)
cat > "$STAGE/DEBIAN/postinst" <<'EOF'
#!/bin/sh
set -e
chmod 755 /usr/bin/ibadat /opt/ibadat/ibadat.py 2>/dev/null || true
if command -v python3 >/dev/null 2>&1; then
  python3 -m compileall -q /opt/ibadat >/dev/null 2>&1 || true
fi
if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database -q /usr/share/applications >/dev/null 2>&1 || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
  gtk-update-icon-cache -q -t -f /usr/share/icons/hicolor >/dev/null 2>&1 || true
fi
exit 0
EOF
chmod 755 "$STAGE/DEBIAN/postinst"

cat > "$STAGE/DEBIAN/prerm" <<'EOF'
#!/bin/sh
set -e
rm -rf /opt/ibadat/__pycache__ /opt/ibadat/core/__pycache__ 2>/dev/null || true
exit 0
EOF
chmod 755 "$STAGE/DEBIAN/prerm"

cat > "$STAGE/DEBIAN/postrm" <<'EOF'
#!/bin/sh
set -e
if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database -q /usr/share/applications >/dev/null 2>&1 || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
  gtk-update-icon-cache -q -t -f /usr/share/icons/hicolor >/dev/null 2>&1 || true
fi
exit 0
EOF
chmod 755 "$STAGE/DEBIAN/postrm"

# 11. Normalize all directory permissions to standard 0755 for clean Debian packaging
find "$STAGE" -type d -exec chmod 755 {} +

# 12. Build .deb with fakeroot and xz compression compatible with all Mint/Ubuntu versions
rm -f "$OUT_DEB"
fakeroot dpkg-deb --build -Zxz "$STAGE" "$OUT_DEB"
chmod 644 "$OUT_DEB"

echo "✓ Built successfully: $OUT_DEB"
ls -lh "$OUT_DEB"
