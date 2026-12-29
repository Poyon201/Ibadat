"""Configuration, SQLite persistence, and Linux Mint autostart management for Ibadat."""

from __future__ import annotations

import copy
import datetime as dt
import json
import os
import sqlite3
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

APP_ID = "ibadat"
APP_NAME = "Ibadat"
APP_NAME_BN = "ইবাদত"
APP_VERSION = "1.0.0"

APP_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = APP_DIR / "assets"
ICONS_DIR = ASSETS_DIR / "icons"
AUDIO_DIR = ASSETS_DIR / "audio"
UI_DIR = APP_DIR / "ui"

DATA_DIR = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / APP_ID
USER_AUDIO_DIR = DATA_DIR / "audio"
CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / APP_ID
AUTOSTART_DIR = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "autostart"
APPLICATIONS_DIR = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "applications"

CONFIG_PATH = CONFIG_DIR / "config.json"
DB_PATH = DATA_DIR / "ibadat.db"
AUTOSTART_FILE = AUTOSTART_DIR / "ibadat.desktop"
DESKTOP_FILE = APPLICATIONS_DIR / "ibadat.desktop"

DEFAULT_CONFIG: Dict[str, Any] = {
    "district_id": "feni",
    "method": 1,           # Karachi (standard for Bangladesh)
    "school": 1,           # Hanafi
    "offsets": {
        "Fajr": 0,
        "Sunrise": 0,
        "Dhuhr": 0,
        "Asr": 0,
        "Maghrib": 0,
        "Isha": 0,
    },
    "hijri_offset": 0,
    "notifications_enabled": True,
    "adhan_enabled": True,
    "pre_reminder_minutes": 10,
    "prayer_alerts": {
        "Fajr": {"notify": True, "adhan": True},
        "Dhuhr": {"notify": True, "adhan": True},
        "Asr": {"notify": True, "adhan": True},
        "Maghrib": {"notify": True, "adhan": True},
        "Isha": {"notify": True, "adhan": True},
    },
    "volume": 0.85,
    "custom_adhan_path": "",
    "show_tray_countdown": True,
    "minimize_to_tray": True,
    "start_minimized": False,
    "autostart": False,
    "quran_translation": "bn.bengali",
    "quran_reciter": "ar.alafasy",
    "arabic_font_size": 30,
    "bangla_font_size": 15,
    "tasbih_sound": True,
    "last_read": {"surah": 1, "ayah": 1, "name_bn": "আল-ফাতিহা"},
}


def ensure_dirs() -> None:
    """Create user-writable app data and config directories safely."""
    for d in (DATA_DIR, USER_AUDIO_DIR, CONFIG_DIR):
        try:
            d.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass


def _deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    out = copy.deepcopy(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


class ConfigStore:
    """Thread-safe configuration + SQLite store."""

    def __init__(self) -> None:
        ensure_dirs()
        self._lock = threading.RLock()
        self._config = self._load_config()
        self._conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_db()
        # Sync autostart flag with actual desktop file
        self._config["autostart"] = self.is_autostart_enabled()

    def _load_config(self) -> Dict[str, Any]:
        if CONFIG_PATH.exists():
            try:
                raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    return _deep_merge(DEFAULT_CONFIG, raw)
            except Exception:
                pass
        return copy.deepcopy(DEFAULT_CONFIG)

    def _save_config(self) -> None:
        try:
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            CONFIG_PATH.write_text(
                json.dumps(self._config, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except OSError:
            pass

    def _init_db(self) -> None:
        with self._lock:
            cur = self._conn.cursor()
            cur.executescript(
                """
                CREATE TABLE IF NOT EXISTS prayer_cache (
                    cache_key TEXT PRIMARY KEY,
                    payload TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS quran_cache (
                    cache_key TEXT PRIMARY KEY,
                    payload TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS prayer_tracker (
                    date TEXT NOT NULL,
                    prayer TEXT NOT NULL,
                    status TEXT NOT NULL,
                    PRIMARY KEY (date, prayer)
                );
                CREATE TABLE IF NOT EXISTS tasbih_items (
                    id TEXT PRIMARY KEY,
                    label_bn TEXT NOT NULL,
                    arabic TEXT NOT NULL,
                    target INTEGER NOT NULL DEFAULT 33,
                    count INTEGER NOT NULL DEFAULT 0,
                    total INTEGER NOT NULL DEFAULT 0,
                    is_custom INTEGER NOT NULL DEFAULT 0,
                    sort_order INTEGER NOT NULL DEFAULT 100
                );
                CREATE TABLE IF NOT EXISTS favorites (
                    kind TEXT NOT NULL,
                    item_id TEXT NOT NULL,
                    PRIMARY KEY (kind, item_id)
                );
                """
            )
            self._conn.commit()
            self._seed_tasbih()

    def _seed_tasbih(self) -> None:
        count = self._conn.execute("SELECT COUNT(*) FROM tasbih_items").fetchone()[0]
        if count > 0:
            return
        defaults = [
            ("subhanallah", "সুবহানাল্লাহ", "سُبْحَانَ اللَّهِ", 33, 0, 0, 0, 1),
            ("alhamdulillah", "আলহামদুলিল্লাহ", "الْحَمْدُ لِلَّهِ", 33, 0, 0, 0, 2),
            ("allahuakbar", "আল্লাহু আকবার", "اللَّهُ أَكْبَرُ", 34, 0, 0, 0, 3),
            ("la_ilaha", "লা ইলাহা ইল্লাল্লাহ", "لَا إِلَٰهَ إِلَّا اللَّهُ", 100, 0, 0, 0, 4),
            ("astaghfirullah", "আস্তাগফিরুল্লাহ", "أَسْتَغْفِرُ اللَّهَ", 100, 0, 0, 0, 5),
            ("subhanallah_wabihamdihi", "সুবহানাল্লাহি ওয়া বিহামদিহি", "سُبْحَانَ اللَّهِ وَبِحَمْدِهِ", 100, 0, 0, 0, 6),
            ("durood", "দরূদ শরীফ", "اللَّهُمَّ صَلِّ عَلَى مُحَمَّدٍ", 100, 0, 0, 0, 7),
        ]
        self._conn.executemany(
            """
            INSERT INTO tasbih_items (id, label_bn, arabic, target, count, total, is_custom, sort_order)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            defaults,
        )
        self._conn.commit()

    def get_config(self) -> Dict[str, Any]:
        with self._lock:
            self._config["autostart"] = self.is_autostart_enabled()
            return copy.deepcopy(self._config)

    def update_config(self, partial: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            if "autostart" in partial:
                self.set_autostart(bool(partial["autostart"]))
            self._config = _deep_merge(self._config, partial)
            self._config["autostart"] = self.is_autostart_enabled()
            self._save_config()
            return copy.deepcopy(self._config)

    # --- Desktop / Autostart ---
    def is_autostart_enabled(self) -> bool:
        return AUTOSTART_FILE.exists()

    def desktop_entry_content(self, minimized: bool = False) -> str:
        system_bin = Path("/usr/bin/ibadat")
        if system_bin.exists():
            exec_cmd = str(system_bin)
            icon_val = APP_ID
        else:
            exec_cmd = f"/usr/bin/python3 {APP_DIR / 'ibadat.py'}"
            icon_val = str(ICONS_DIR / "ibadat.png")
        if minimized:
            exec_cmd += " --minimized"
        return (
            "[Desktop Entry]\n"
            "Type=Application\n"
            "Version=1.0\n"
            "Name=Ibadat\n"
            "Name[bn]=ইবাদত\n"
            "GenericName=Islamic Desktop App\n"
            "Comment=Bangla Islamic companion: Prayer Times, Adhan, Al-Quran, Duas, Hadith & Tasbih\n"
            "Comment[bn]=নামাজের সময়সূচি, আজান, আল-কুরআন, দোয়া, হাদীস ও তাসবীহ\n"
            f"Exec={exec_cmd}\n"
            f"Path={APP_DIR}\n"
            f"Icon={icon_val}\n"
            "Terminal=false\n"
            "Categories=Utility;Education;\n"
            "StartupNotify=true\n"
            "X-GNOME-Autostart-enabled=true\n"
        )

    def set_autostart(self, enabled: bool) -> bool:
        try:
            if enabled:
                AUTOSTART_DIR.mkdir(parents=True, exist_ok=True)
                AUTOSTART_FILE.write_text(
                    self.desktop_entry_content(minimized=True),
                    encoding="utf-8",
                )
            else:
                if AUTOSTART_FILE.exists():
                    AUTOSTART_FILE.unlink()
            return True
        except OSError:
            return False

    # --- Cache helpers ---
    def get_cache(self, table: str, key: str) -> Optional[Dict[str, Any]]:
        if table not in ("prayer_cache", "quran_cache"):
            return None
        with self._lock:
            row = self._conn.execute(
                f"SELECT payload FROM {table} WHERE cache_key = ?", (key,)
            ).fetchone()
            if not row:
                return None
            try:
                return json.loads(row["payload"])
            except Exception:
                return None

    def set_cache(self, table: str, key: str, payload: Dict[str, Any]) -> None:
        if table not in ("prayer_cache", "quran_cache"):
            return
        now = dt.datetime.now().isoformat(timespec="seconds")
        with self._lock:
            self._conn.execute(
                f"""
                INSERT INTO {table} (cache_key, payload, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(cache_key) DO UPDATE SET payload = excluded.payload, updated_at = excluded.updated_at
                """,
                (key, json.dumps(payload, ensure_ascii=False), now),
            )
            self._conn.commit()

    def get_cache_stats(self) -> Dict[str, int]:
        with self._lock:
            p = self._conn.execute("SELECT COUNT(*) FROM prayer_cache").fetchone()[0]
            q = self._conn.execute("SELECT COUNT(*) FROM quran_cache").fetchone()[0]
            return {"prayer_days": int(p), "quran_surahs": int(q)}

    def clear_cache(self) -> None:
        with self._lock:
            self._conn.execute("DELETE FROM prayer_cache")
            self._conn.execute("DELETE FROM quran_cache")
            self._conn.commit()

    # --- Prayer tracker ---
    def get_tracker_range(self, start_date: str, end_date: str) -> Dict[str, Dict[str, str]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT date, prayer, status FROM prayer_tracker WHERE date >= ? AND date <= ?",
                (start_date, end_date),
            ).fetchall()
            result: Dict[str, Dict[str, str]] = {}
            for r in rows:
                result.setdefault(r["date"], {})[r["prayer"]] = r["status"]
            return result

    def set_tracker_status(self, date_str: str, prayer: str, status: str) -> None:
        with self._lock:
            if not status or status == "pending":
                self._conn.execute(
                    "DELETE FROM prayer_tracker WHERE date = ? AND prayer = ?",
                    (date_str, prayer),
                )
            else:
                self._conn.execute(
                    """
                    INSERT INTO prayer_tracker (date, prayer, status)
                    VALUES (?, ?, ?)
                    ON CONFLICT(date, prayer) DO UPDATE SET status = excluded.status
                    """,
                    (date_str, prayer, status),
                )
            self._conn.commit()

    def get_tracker_summary(self) -> Dict[str, Any]:
        today = dt.date.today()
        week_start = today - dt.timedelta(days=6)
        month_start = today - dt.timedelta(days=29)
        data = self.get_tracker_range(month_start.isoformat(), today.isoformat())
        obligatory = ("Fajr", "Dhuhr", "Asr", "Maghrib", "Isha")

        week_completed = 0
        month_completed = 0
        jamaah_count = 0
        qaza_count = 0
        daily_bars: List[Dict[str, Any]] = []

        for i in range(6, -1, -1):
            d = today - dt.timedelta(days=i)
            ds = d.isoformat()
            day_map = data.get(ds, {})
            done = sum(1 for p in obligatory if day_map.get(p) in ("done", "jamaah"))
            week_completed += done
            daily_bars.append({"date": ds, "day_num": d.day, "weekday": d.weekday(), "done": done})

        for ds, day_map in data.items():
            for p in obligatory:
                st = day_map.get(p)
                if st in ("done", "jamaah"):
                    month_completed += 1
                if st == "jamaah":
                    jamaah_count += 1
                elif st == "qaza":
                    qaza_count += 1

        # Compute current streak (days ending today or yesterday with all 5 prayed)
        streak = 0
        cursor = today
        if sum(1 for p in obligatory if data.get(today.isoformat(), {}).get(p) in ("done", "jamaah")) < 5:
            cursor = today - dt.timedelta(days=1)
        for _ in range(30):
            day_map = data.get(cursor.isoformat(), {})
            if sum(1 for p in obligatory if day_map.get(p) in ("done", "jamaah")) == 5:
                streak += 1
                cursor -= dt.timedelta(days=1)
            else:
                break

        return {
            "today": data.get(today.isoformat(), {}),
            "week_completed": week_completed,
            "week_total": 35,
            "month_completed": month_completed,
            "month_total": 150,
            "jamaah_count": jamaah_count,
            "qaza_count": qaza_count,
            "streak": streak,
            "daily_bars": daily_bars,
            "month_map": data,
        }

    # --- Tasbih ---
    def get_tasbih_items(self) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM tasbih_items ORDER BY sort_order ASC, id ASC"
            ).fetchall()
            return [dict(r) for r in rows]

    def update_tasbih(self, item_id: str, count: int, total: int, target: Optional[int] = None) -> List[Dict[str, Any]]:
        with self._lock:
            if target is not None:
                self._conn.execute(
                    "UPDATE tasbih_items SET count = ?, total = ?, target = ? WHERE id = ?",
                    (max(0, count), max(0, total), max(0, target), item_id),
                )
            else:
                self._conn.execute(
                    "UPDATE tasbih_items SET count = ?, total = ? WHERE id = ?",
                    (max(0, count), max(0, total), item_id),
                )
            self._conn.commit()
            return self.get_tasbih_items()

    def add_tasbih_item(self, label_bn: str, arabic: str, target: int) -> List[Dict[str, Any]]:
        import time

        item_id = f"custom_{int(time.time() * 1000)}"
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO tasbih_items (id, label_bn, arabic, target, count, total, is_custom, sort_order)
                VALUES (?, ?, ?, ?, 0, 0, 1, 200)
                """,
                (item_id, label_bn.strip(), arabic.strip(), max(0, int(target))),
            )
            self._conn.commit()
            return self.get_tasbih_items()

    def delete_tasbih_item(self, item_id: str) -> List[Dict[str, Any]]:
        with self._lock:
            self._conn.execute(
                "DELETE FROM tasbih_items WHERE id = ? AND is_custom = 1", (item_id,)
            )
            self._conn.commit()
            return self.get_tasbih_items()

    # --- Favorites ---
    def get_favorites(self) -> Dict[str, List[str]]:
        with self._lock:
            rows = self._conn.execute("SELECT kind, item_id FROM favorites").fetchall()
            out: Dict[str, List[str]] = {"dua": [], "hadith": [], "surah": []}
            for r in rows:
                out.setdefault(r["kind"], []).append(r["item_id"])
            return out

    def toggle_favorite(self, kind: str, item_id: str) -> Dict[str, List[str]]:
        with self._lock:
            exists = self._conn.execute(
                "SELECT 1 FROM favorites WHERE kind = ? AND item_id = ?", (kind, item_id)
            ).fetchone()
            if exists:
                self._conn.execute(
                    "DELETE FROM favorites WHERE kind = ? AND item_id = ?", (kind, item_id)
                )
            else:
                self._conn.execute(
                    "INSERT INTO favorites (kind, item_id) VALUES (?, ?)", (kind, item_id)
                )
            self._conn.commit()
            return self.get_favorites()
