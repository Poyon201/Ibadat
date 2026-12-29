"""GStreamer 1.0 audio player for Adhan, Quran recitation streaming, and Tasbih click."""

from __future__ import annotations

import math
import struct
import threading
import urllib.request
import wave
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from .config import AUDIO_DIR, USER_AUDIO_DIR, ConfigStore

try:
    import gi

    gi.require_version("Gst", "1.0")
    from gi.repository import GLib, Gst

    Gst.init(None)
    _HAS_GST = True
except Exception:
    _HAS_GST = False

# Reliable public soothing Adhan MP3 mirror URLs (tried sequentially if missing)
ADHAN_DOWNLOAD_URLS = [
    "https://www.islamcan.com/audio/adhan/azan1.mp3",
    "https://www.islamcan.com/audio/adhan/azan2.mp3",
    "https://archive.org/download/AthanMakkah/Athan%20Makkah.mp3",
]


def ensure_builtin_wavs() -> Dict[str, Path]:
    """Return bundled soothing mosque chime & soft tasbih click WAVs, generating in user dir if absent."""
    sys_chime = AUDIO_DIR / "chime.wav"
    sys_click = AUDIO_DIR / "tasbih_click.wav"
    if sys_chime.exists() and sys_click.exists():
        return {"chime": sys_chime, "click": sys_click}

    USER_AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    chime_path = sys_chime if sys_chime.exists() else USER_AUDIO_DIR / "chime.wav"
    click_path = sys_click if sys_click.exists() else USER_AUDIO_DIR / "tasbih_click.wav"

    if not chime_path.exists():
        sample_rate = 22050
        # Gentle ascending Hijaz-inspired harmonic bell motif (approx 7 seconds)
        notes = [
            (293.66, 0.0, 2.2, 0.28),   # D4
            (311.13, 0.85, 2.2, 0.24),  # Eb4
            (369.99, 1.75, 2.6, 0.28),  # F#4
            (392.00, 2.75, 2.6, 0.26),  # G4
            (440.00, 3.85, 3.2, 0.30),  # A4
        ]
        total_samples = int(sample_rate * 7.2)
        buf = [0.0] * total_samples
        for freq, start, dur, amp in notes:
            s0 = int(start * sample_rate)
            n = int(dur * sample_rate)
            for i in range(n):
                idx = s0 + i
                if idx >= total_samples:
                    break
                t = i / sample_rate
                env = min(1.0, t / 0.08) * math.exp(-t * 1.45)
                val = (
                    math.sin(2 * math.pi * freq * t) * 0.65
                    + math.sin(2 * math.pi * freq * 2.0 * t) * 0.22
                    + math.sin(2 * math.pi * freq * 3.0 * t) * 0.08
                )
                buf[idx] += amp * env * val

        with wave.open(str(chime_path), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            frames = bytearray()
            for sample in buf:
                clamped = max(-0.95, min(0.95, sample))
                frames.extend(struct.pack("<h", int(clamped * 32767)))
            wf.writeframes(bytes(frames))

    if not click_path.exists():
        sample_rate = 22050
        n = int(sample_rate * 0.045)
        frames = bytearray()
        for i in range(n):
            t = i / sample_rate
            env = math.exp(-t * 95.0)
            val = math.sin(2 * math.pi * 680.0 * t) * 0.28 * env
            frames.extend(struct.pack("<h", int(max(-1.0, min(1.0, val)) * 32767)))
        with wave.open(str(click_path), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            wf.writeframes(bytes(frames))

    return {"chime": chime_path, "click": click_path}


class AudioPlayer:
    """Unified GStreamer player for Adhan and Quran recitation."""

    def __init__(self, store: ConfigStore, on_state: Optional[Callable[[Dict[str, Any]], None]] = None) -> None:
        self.store = store
        self.on_state = on_state
        self._builtin = ensure_builtin_wavs()
        self._player = None
        self._click_player = None
        self._mode = "idle"  # idle | adhan | quran
        self._meta: Dict[str, Any] = {}
        self._is_playing = False
        self._downloading_adhan = False
        self._poll_timer = None

        if _HAS_GST:
            self._player = Gst.ElementFactory.make("playbin", "ibadat_player")
            if self._player:
                self._player.set_property("volume", float(self.store.get_config().get("volume", 0.85)))
                bus = self._player.get_bus()
                bus.add_signal_watch()
                bus.connect("message::eos", self._on_eos)
                bus.connect("message::error", self._on_error)
            self._click_player = Gst.ElementFactory.make("playbin", "ibadat_click")
            if self._click_player:
                self._click_player.set_property("uri", self._builtin["click"].resolve().as_uri())
                self._click_player.set_property("volume", 0.45)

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
        return self._builtin["chime"]

    def adhan_status(self) -> Dict[str, Any]:
        cfg = self.store.get_config()
        custom = str(cfg.get("custom_adhan_path", "")).strip()
        if custom and Path(custom).exists():
            return {"kind": "custom", "label_bn": Path(custom).name, "path": custom, "has_mp3": True}
        for candidate in (USER_AUDIO_DIR / "adhan.mp3", AUDIO_DIR / "adhan.mp3"):
            if candidate.exists() and candidate.stat().st_size > 20000:
                return {"kind": "downloaded", "label_bn": "সংরক্ষিত আজান (MP3)", "path": str(candidate), "has_mp3": True}
        return {"kind": "chime", "label_bn": "বিল্ট-ইন সুরেলা ধ্বনি (অনলাইনে আজান ডাউনলোড করুন)", "path": str(self._builtin["chime"]), "has_mp3": False}

    def download_adhan_async(self, callback: Optional[Callable[[bool, str], None]] = None) -> None:
        if self._downloading_adhan:
            return
        self._downloading_adhan = True

        def worker() -> None:
            USER_AUDIO_DIR.mkdir(parents=True, exist_ok=True)
            mp3 = USER_AUDIO_DIR / "adhan.mp3"
            tmp = USER_AUDIO_DIR / "adhan.mp3.tmp"
            ok = False
            msg = "ডাউনলোড করা যায়নি। ইন্টারনেট সংযোগ পরীক্ষা করুন।"
            for url in ADHAN_DOWNLOAD_URLS:
                try:
                    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 IbadatDesktop/1.0"})
                    with urllib.request.urlopen(req, timeout=18) as resp:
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
            self._downloading_adhan = False
            if callback:
                callback(ok, msg)

        threading.Thread(target=worker, daemon=True).start()

    def _on_eos(self, _bus: Any, _msg: Any) -> None:
        self._is_playing = False
        ended_mode = self._mode
        ended_meta = dict(self._meta)
        if self._player:
            self._player.set_state(Gst.State.NULL)
        if ended_mode == "adhan":
            self._mode = "idle"
            self._meta = {}
        else:
            self._meta["ended"] = True
        self._emit()
        if ended_mode == "quran" and self.on_state:
            # UI can auto-advance ayah/surah when ended is True
            self._meta["ended"] = False

    def _on_error(self, _bus: Any, msg: Any) -> None:
        err, _dbg = msg.parse_error()
        self._is_playing = False
        if self._player:
            self._player.set_state(Gst.State.NULL)
        self._meta["error"] = str(err)
        self._emit()

    def _start_poll(self) -> None:
        if not _HAS_GST or self._poll_timer is not None:
            return

        def tick() -> bool:
            if not self._is_playing:
                self._poll_timer = None
                return False
            self._emit()
            return True

        self._poll_timer = GLib.timeout_add(700, tick)

    def _play_uri(self, uri: str, mode: str, meta: Dict[str, Any]) -> None:
        if not self._player:
            return
        self._player.set_state(Gst.State.NULL)
        self._player.set_property("uri", uri)
        self._player.set_property("volume", float(self.store.get_config().get("volume", 0.85)))
        self._mode = mode
        self._meta = dict(meta)
        self._meta.pop("error", None)
        self._meta.pop("ended", None)
        self._player.set_state(Gst.State.PLAYING)
        self._is_playing = True
        self._start_poll()
        self._emit()

    def play_adhan(self, title_bn: str = "আজান") -> None:
        path = self.get_adhan_file()
        self._play_uri(path.resolve().as_uri(), "adhan", {"title": title_bn, "file": path.name})

    def play_quran(self, url: str, meta: Dict[str, Any]) -> None:
        self._play_uri(url, "quran", meta)

    def toggle_pause(self) -> None:
        if not self._player or self._mode == "idle":
            return
        if self._is_playing:
            self._player.set_state(Gst.State.PAUSED)
            self._is_playing = False
        else:
            self._player.set_state(Gst.State.PLAYING)
            self._is_playing = True
            self._start_poll()
        self._emit()

    def stop(self) -> None:
        if not self._player:
            return
        self._player.set_state(Gst.State.NULL)
        self._is_playing = False
        self._mode = "idle"
        self._meta = {}
        self._emit()

    def seek(self, seconds: float) -> None:
        if not self._player or self._mode == "idle":
            return
        ns = max(0, int(seconds * Gst.SECOND))
        self._player.seek_simple(Gst.Format.TIME, Gst.SeekFlags.FLUSH | Gst.SeekFlags.KEY_UNIT, ns)
        self._emit()

    def set_volume(self, volume: float) -> None:
        vol = max(0.0, min(1.0, float(volume)))
        if self._player:
            self._player.set_property("volume", vol)
        self.store.update_config({"volume": vol})
        self._emit()

    def play_click(self) -> None:
        if not self._click_player:
            return
        if not self.store.get_config().get("tasbih_sound", True):
            return
        self._click_player.set_state(Gst.State.NULL)
        self._click_player.set_state(Gst.State.PLAYING)

    def get_state(self) -> Dict[str, Any]:
        pos = 0.0
        dur = 0.0
        if self._player and self._mode != "idle":
            ok_p, pos_ns = self._player.query_position(Gst.Format.TIME)
            ok_d, dur_ns = self._player.query_duration(Gst.Format.TIME)
            if ok_p and pos_ns >= 0:
                pos = pos_ns / Gst.SECOND
            if ok_d and dur_ns > 0:
                dur = dur_ns / Gst.SECOND
        return {
            "mode": self._mode,
            "playing": self._is_playing,
            "position": round(pos, 2),
            "duration": round(dur, 2),
            "volume": float(self.store.get_config().get("volume", 0.85)),
            "meta": self._meta,
            "adhan": self.adhan_status(),
        }
