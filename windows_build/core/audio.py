"""pygame.mixer audio engine for Adhan, cached Quran MP3 streaming, and Tasbih click."""

from __future__ import annotations

import hashlib
import os
import threading
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from .config import AUDIO_DIR, QURAN_AUDIO_CACHE_DIR, USER_AUDIO_DIR, ConfigStore

# Silence pygame welcome banner in console builds
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

try:
    import pygame

    pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=1024)
    _HAS_PYGAME = True
except Exception:
    pygame = None  # type: ignore[assignment]
    _HAS_PYGAME = False

ADHAN_DOWNLOAD_URLS = [
    "https://www.islamcan.com/audio/adhan/azan1.mp3",
    "https://www.islamcan.com/audio/adhan/azan2.mp3",
    "https://archive.org/download/AthanMakkah/Athan%20Makkah.mp3",
]


class PygameAudioPlayer:
    """Cross-platform Adhan & Quran audio player backed by pygame.mixer."""

    def __init__(
        self,
        store: ConfigStore,
        on_state: Optional[Callable[[Dict[str, Any]], None]] = None,
    ) -> None:
        self.store = store
        self.on_state = on_state
        self._mode = "idle"  # idle | adhan | quran
        self._title = ""
        self._subtitle = ""
        self._error = ""
        self._playing = False
        self._paused = False
        self._downloading = False
        self._click_sound = None
        self._lock = threading.Lock()

        if _HAS_PYGAME:
            vol = float(self.store.get_config().get("volume", 0.85))
            pygame.mixer.music.set_volume(vol)
            click_wav = AUDIO_DIR / "tasbih_click.wav"
            if click_wav.exists():
                try:
                    self._click_sound = pygame.mixer.Sound(str(click_wav))
                    self._click_sound.set_volume(0.4)
                except Exception:
                    self._click_sound = None

    def _emit(self) -> None:
        if self.on_state:
            self.on_state(self.get_state())

    def get_adhan_file(self) -> Path:
        cfg = self.store.get_config()
        custom = str(cfg.get("custom_adhan_path", "")).strip()
        if custom and Path(custom).exists():
            return Path(custom)
        for candidate in (USER_AUDIO_DIR / "adhan.mp3", AUDIO_DIR / "adhan.mp3"):
            if candidate.exists() and candidate.stat().st_size > 20000:
                return candidate
        return AUDIO_DIR / "chime.wav"

    def adhan_status(self) -> Dict[str, Any]:
        cfg = self.store.get_config()
        custom = str(cfg.get("custom_adhan_path", "")).strip()
        if custom and Path(custom).exists():
            return {"kind": "custom", "label_bn": Path(custom).name, "has_mp3": True}
        for candidate in (USER_AUDIO_DIR / "adhan.mp3", AUDIO_DIR / "adhan.mp3"):
            if candidate.exists() and candidate.stat().st_size > 20000:
                return {"kind": "downloaded", "label_bn": "সংরক্ষিত আজান (MP3)", "has_mp3": True}
        return {"kind": "chime", "label_bn": "বিল্ট-ইন সুরেলা ধ্বনি", "has_mp3": False}

    def download_adhan_async(self, callback: Optional[Callable[[bool, str], None]] = None) -> None:
        if self._downloading:
            return
        self._downloading = True

        def worker() -> None:
            USER_AUDIO_DIR.mkdir(parents=True, exist_ok=True)
            mp3 = USER_AUDIO_DIR / "adhan.mp3"
            tmp = USER_AUDIO_DIR / "adhan.mp3.tmp"
            ok = False
            msg = "ডাউনলোড করা যায়নি। ইন্টারনেট সংযোগ পরীক্ষা করুন।"
            for url in ADHAN_DOWNLOAD_URLS:
                try:
                    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 IbadatDesktop/1.0"})
                    with urllib.request.urlopen(req, timeout=20) as resp:
                        data = resp.read()
                    if len(data) > 40000:
                        tmp.write_bytes(data)
                        tmp.replace(mp3)
                        ok = True
                        msg = "সুরেলা আজান সফলভাবে ডাউনলোড হয়েছে।"
                        break
                except Exception:
                    if tmp.exists():
                        try:
                            tmp.unlink()
                        except OSError:
                            pass
            self._downloading = False
            if callback:
                callback(ok, msg)

        threading.Thread(target=worker, daemon=True).start()

    def _play_file(self, path: Path, mode: str, title: str, subtitle: str = "") -> None:
        if not _HAS_PYGAME:
            self._error = "অডিও ডিভাইস পাওয়া যায়নি"
            self._emit()
            return
        with self._lock:
            try:
                pygame.mixer.music.stop()
                pygame.mixer.music.load(str(path))
                pygame.mixer.music.set_volume(float(self.store.get_config().get("volume", 0.85)))
                pygame.mixer.music.play()
                self._mode = mode
                self._title = title
                self._subtitle = subtitle
                self._error = ""
                self._playing = True
                self._paused = False
            except Exception as exc:
                self._error = str(exc)
                self._playing = False
        self._emit()

    def play_adhan(self, title_bn: str = "আজান") -> None:
        path = self.get_adhan_file()
        self._play_file(path, "adhan", title_bn, "ইবাদত আজান প্লেয়ার")

    def play_quran_url(self, url: str, title: str, subtitle: str = "") -> None:
        """Download Quran MP3 into local cache in a background thread, then play with pygame."""
        self._mode = "quran"
        self._title = title
        self._subtitle = "অডিও লোড হচ্ছে..."
        self._error = ""
        self._playing = False
        self._emit()

        def worker() -> None:
            QURAN_AUDIO_CACHE_DIR.mkdir(parents=True, exist_ok=True)
            key = hashlib.sha1(url.encode("utf-8")).hexdigest()
            cached = QURAN_AUDIO_CACHE_DIR / f"{key}.mp3"
            if not (cached.exists() and cached.stat().st_size > 2000):
                tmp = cached.with_suffix(".tmp")
                try:
                    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 IbadatDesktop/1.0"})
                    with urllib.request.urlopen(req, timeout=25) as resp:
                        tmp.write_bytes(resp.read())
                    tmp.replace(cached)
                except Exception:
                    if tmp.exists():
                        try:
                            tmp.unlink()
                        except OSError:
                            pass
                    self._error = "অডিও ডাউনলোড করা যায়নি। ইন্টারনেট পরীক্ষা করুন।"
                    self._subtitle = self._error
                    self._emit()
                    return
            self._play_file(cached, "quran", title, subtitle)

        threading.Thread(target=worker, daemon=True).start()

    def toggle_pause(self) -> None:
        if not _HAS_PYGAME or self._mode == "idle":
            return
        if self._paused:
            pygame.mixer.music.unpause()
            self._paused = False
            self._playing = True
        elif self._playing:
            pygame.mixer.music.pause()
            self._paused = True
            self._playing = False
        self._emit()

    def stop(self) -> None:
        if _HAS_PYGAME:
            try:
                pygame.mixer.music.stop()
            except Exception:
                pass
        self._mode = "idle"
        self._title = ""
        self._subtitle = ""
        self._error = ""
        self._playing = False
        self._paused = False
        self._emit()

    def set_volume(self, volume: float) -> None:
        vol = max(0.0, min(1.0, float(volume)))
        if _HAS_PYGAME:
            try:
                pygame.mixer.music.set_volume(vol)
            except Exception:
                pass
        self.store.update_config({"volume": vol})
        self._emit()

    def play_click(self) -> None:
        if not _HAS_PYGAME or not self._click_sound:
            return
        if not self.store.get_config().get("tasbih_sound", True):
            return
        try:
            self._click_sound.play()
        except Exception:
            pass

    def poll(self) -> None:
        """Detect end of playback when called periodically from UI timer."""
        if not _HAS_PYGAME or not self._playing or self._paused:
            return
        try:
            if not pygame.mixer.music.get_busy():
                self.stop()
        except Exception:
            pass

    def get_state(self) -> Dict[str, Any]:
        return {
            "mode": self._mode,
            "playing": self._playing,
            "paused": self._paused,
            "title": self._title,
            "subtitle": self._subtitle,
            "error": self._error,
            "volume": float(self.store.get_config().get("volume", 0.85)),
            "adhan": self.adhan_status(),
        }
