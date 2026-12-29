#!/usr/bin/env bash
# ==============================================================================
# Ibadat (ইবাদত) — Easy One-Click Setup for Linux Mint Cinnamon
# Installs any missing system packages, sets up custom icon, Mint Menu shortcut,
# optional Auto-Start on boot, and downloads soothing Adhan MP3 audio.
# ==============================================================================
set -e

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ICON_SRC="$APP_DIR/assets/icons/ibadat.png"
AUDIO_DIR="$APP_DIR/assets/audio"
APPS_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
AUTOSTART_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/autostart"
HICOLOR_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor"
DESKTOP_FILE="$APPS_DIR/ibadat.desktop"
AUTOSTART_FILE="$AUTOSTART_DIR/ibadat.desktop"

echo "=================================================="
echo "   ইবাদত (Ibadat) — Linux Mint Cinnamon Setup"
echo "=================================================="

# 1. Check and install required Linux Mint packages (only if missing)
MISSING_PKGS=()
check_gi() {
  python3 -c "import gi; gi.require_version('$1', '$2'); __import__('gi.repository.$1')" >/dev/null 2>&1 || return 1
}

check_gi Gtk 3.0 || MISSING_PKGS+=(python3-gi gir1.2-gtk-3.0)
check_gi XApp 1.0 || MISSING_PKGS+=(gir1.2-xapp-1.0)
check_gi Notify 0.7 || MISSING_PKGS+=(gir1.2-notify-0.7 libnotify-bin)
check_gi Gst 1.0 || MISSING_PKGS+=(gir1.2-gstreamer-1.0 gstreamer1.0-plugins-base gstreamer1.0-plugins-good gstreamer1.0-plugins-ugly)
check_gi WebKit2 4.1 || MISSING_PKGS+=(gir1.2-webkit2-4.1)

fc-list :lang=bn | grep -q . || MISSING_PKGS+=(fonts-noto-core)
fc-list :lang=ar | grep -q . || MISSING_PKGS+=(fonts-noto-core)
python3 -c "import PIL" >/dev/null 2>&1 || MISSING_PKGS+=(python3-pil)

if [ ${#MISSING_PKGS[@]} -gt 0 ]; then
  echo "→ Installing missing packages: ${MISSING_PKGS[*]}"
  sudo apt-get update
  sudo apt-get install -y "${MISSING_PKGS[@]}"
else
  echo "✓ All required Linux Mint packages are already installed."
fi

# 2. Make launcher executable
chmod +x "$APP_DIR/ibadat.py" "$APP_DIR/setup.sh" "$APP_DIR/uninstall.sh" 2>/dev/null || true

# 3. Ensure built-in fallback audio chimes exist
mkdir -p "$AUDIO_DIR"
python3 -c "import sys; sys.path.insert(0, '$APP_DIR'); from core.audio import ensure_builtin_wavs; ensure_builtin_wavs()"

# 4. Try downloading soothing Adhan MP3 if not already present
if [ ! -s "$AUDIO_DIR/adhan.mp3" ]; then
  echo "→ Downloading soothing Adhan MP3..."
  for url in \
    "https://www.islamcan.com/audio/adhan/azan1.mp3" \
    "https://www.islamcan.com/audio/adhan/azan2.mp3" \
    "https://archive.org/download/AthanMakkah/Athan%20Makkah.mp3"; do
    if curl -fsSL --max-time 25 -A "Mozilla/5.0" "$url" -o "$AUDIO_DIR/adhan.mp3.tmp"; then
      if [ "$(wc -c < "$AUDIO_DIR/adhan.mp3.tmp")" -gt 40000 ]; then
        mv "$AUDIO_DIR/adhan.mp3.tmp" "$AUDIO_DIR/adhan.mp3"
        echo "✓ Soothing Adhan audio downloaded."
        break
      fi
    fi
    rm -f "$AUDIO_DIR/adhan.mp3.tmp"
  done
  if [ ! -s "$AUDIO_DIR/adhan.mp3" ]; then
    echo "ℹ Could not download Adhan MP3 right now (offline?). Built-in gentle chime is ready, and the app will auto-download Adhan when online."
  fi
else
  echo "✓ Adhan audio is already present."
fi

# 5. Install multi-size custom app icons into hicolor theme
echo "→ Installing custom black-and-gold icon..."
for size in 24 32 48 64 128 256 512; do
  src="$APP_DIR/assets/icons/ibadat-${size}.png"
  if [ -f "$src" ]; then
    mkdir -p "$HICOLOR_DIR/${size}x${size}/apps"
    cp "$src" "$HICOLOR_DIR/${size}x${size}/apps/ibadat.png"
  fi
done
command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -f -t "$HICOLOR_DIR" >/dev/null 2>&1 || true

# 6. Create Mint Menu desktop shortcut named "Ibadat"
mkdir -p "$APPS_DIR"
cat > "$DESKTOP_FILE" <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=Ibadat
Name[bn]=ইবাদত
GenericName=Islamic Desktop App
Comment=Bangla Islamic companion: Prayer Times, Adhan, Al-Quran, Duas, Hadith & Tasbih
Comment[bn]=নামাজের সময়সূচি, আজান, আল-কুরআন, দোয়া, হাদীস ও তাসবীহ
Exec=/usr/bin/python3 $APP_DIR/ibadat.py
Path=$APP_DIR
Icon=$ICON_SRC
Terminal=false
Categories=Utility;Education;
StartupNotify=true
EOF
chmod +x "$DESKTOP_FILE"
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$APPS_DIR" >/dev/null 2>&1 || true
echo "✓ Mint Menu shortcut created at: $DESKTOP_FILE"

# 7. Optional Auto-Start on boot (pass --enable-autostart to enable non-interactively)
ENABLE_AUTOSTART="ask"
if [ "${1:-}" = "--enable-autostart" ]; then
  ENABLE_AUTOSTART="yes"
elif [ "${1:-}" = "--no-autostart" ]; then
  ENABLE_AUTOSTART="no"
fi

if [ "$ENABLE_AUTOSTART" = "ask" ] && [ -t 0 ]; then
  read -r -p "Enable Auto-Start when Linux Mint boots? (y/N): " ans
  case "$ans" in
    [Yy]*) ENABLE_AUTOSTART="yes" ;;
    *) ENABLE_AUTOSTART="no" ;;
  esac
fi

if [ "$ENABLE_AUTOSTART" = "yes" ]; then
  mkdir -p "$AUTOSTART_DIR"
  cat > "$AUTOSTART_FILE" <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=Ibadat
Name[bn]=ইবাদত
Comment=Start Ibadat silently in the Cinnamon panel tray on login
Exec=/usr/bin/python3 $APP_DIR/ibadat.py --minimized
Path=$APP_DIR
Icon=$ICON_SRC
Terminal=false
Categories=Utility;
X-GNOME-Autostart-enabled=true
EOF
  echo "✓ Auto-Start enabled at: $AUTOSTART_FILE"
else
  echo "ℹ Auto-Start can be turned on anytime inside Ibadat → সেটিংস."
fi

echo ""
echo "=================================================="
echo "   ✓ Setup Complete! Open 'Ibadat' from Mint Menu"
echo "   Or run: python3 $APP_DIR/ibadat.py"
echo "=================================================="
