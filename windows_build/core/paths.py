"""Cross-platform path resolution with PyInstaller (_MEIPASS) support."""

from __future__ import annotations

import os
import sys
from pathlib import Path

IS_WINDOWS = sys.platform.startswith("win")
IS_FROZEN = bool(getattr(sys, "frozen", False))


def get_bundle_dir() -> Path:
    """Return directory containing bundled read-only assets (PyInstaller safe)."""
    if IS_FROZEN and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent.parent


def get_user_data_dir() -> Path:
    """Return writable per-user data directory on Windows, Linux, or macOS."""
    if IS_WINDOWS:
        base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA") or str(Path.home())
        return Path(base) / "Ibadat"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Ibadat"
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "ibadat"


def get_user_config_dir() -> Path:
    """Return writable per-user config directory on Windows, Linux, or macOS."""
    if IS_WINDOWS:
        base = os.environ.get("APPDATA") or str(Path.home())
        return Path(base) / "Ibadat"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Ibadat"
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "ibadat"


APP_DIR = get_bundle_dir()
ASSETS_DIR = APP_DIR / "assets"
ICONS_DIR = ASSETS_DIR / "icons"
AUDIO_DIR = ASSETS_DIR / "audio"

DATA_DIR = get_user_data_dir()
USER_AUDIO_DIR = DATA_DIR / "audio"
QURAN_AUDIO_CACHE_DIR = DATA_DIR / "quran_audio"
CONFIG_DIR = get_user_config_dir()
CONFIG_PATH = CONFIG_DIR / "config.json"
DB_PATH = DATA_DIR / "ibadat.db"
