# Ibadat (ইবাদত) — Windows & Cross-Platform Build

A sleek dark-obsidian & gold Islamic desktop app built with **PyQt6** (for crisp Bengali conjuncts and Arabic RTL text shaping), **pystray** (Windows system tray), **plyer** (Windows desktop notifications), and **pygame** (Adhan & cached Quran MP3 playback).

## Automatic Build via GitHub Actions (No Windows PC needed)
1. Push this entire repository to GitHub (on `main` or `master`, or push a version tag like `v1.0.0`).
2. The workflow at `.github/workflows/build-exe.yml` automatically builds a standalone **`Ibadat.exe`** using PyInstaller on `windows-latest`.
3. Download **`Ibadat.exe`** from:
   - **Releases** tab (created/updated automatically on pushes to `main`/`master` and `v*` tags), or
   - **Actions → Build Windows EXE → Artifacts → `Ibadat-Windows-exe`**.

## Run or Build Locally on Windows
- Run directly:
  ```bat
  pip install -r requirements.txt
  python main.py
  ```
- Build standalone `dist\Ibadat.exe`:
  Double-click **`build_windows.bat`**.

## Included Features
- System tray icon (`pystray`) with live next-prayer countdown tooltip & quick Bangla menu
- All 64 districts of Bangladesh (default: **ফেনী**), Aladhan API (Hanafi method) + offline fallback
- Sehri, Iftar, Ishraq, Tahajjud, 3 prohibited times & custom-painted Qibla compass
- Native desktop notifications (`plyer`) + bundled soothing Adhan audio (`pygame`)
- All 114 Surahs of Al-Quran (Arabic + Bangla translation + cached audio streaming)
- 24 Daily Masnoon Duas, 20 Sahih Hadith, Digital Tasbih dial (`Spacebar`), 5-time Prayer Tracker, and Windows Registry Auto-Start toggle
