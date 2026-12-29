#!/usr/bin/env python3
"""
Ibadat (ইবাদত) — Sleek Dark-Themed Bangla Islamic Desktop App for Linux Mint Cinnamon.
Built with native GTK 3, WebKit2 4.1, XApp.StatusIcon, GStreamer 1.0, and Libnotify.
"""

from __future__ import annotations

import datetime as dt
import json
import sys
import threading
from pathlib import Path
from typing import Any, Dict, Optional, Set

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
try:
    gi.require_version("WebKit2", "4.1")
except ValueError:
    gi.require_version("WebKit2", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk, WebKit2

from core.audio import AudioPlayer
from core.config import APP_NAME_BN, ICONS_DIR, UI_DIR, ConfigStore
from core.content import DUAS, HADITHS
from core.districts import get_all_districts
from core.notifications import Notifier
from core.prayers import OBLIGATORY_PRAYERS, PRAYER_META, PrayerService
from core.quran import RECITERS, TRANSLATIONS, QuranService
from core.tray import CinnamonTray
from core.utils import to_bn


class IbadatApp(Gtk.Application):
    def __init__(self) -> None:
        super().__init__(
            application_id="com.ibadat.desktop",
            flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE,
        )
        self.store = ConfigStore()
        self.prayers = PrayerService(self.store)
        self.quran = QuranService(self.store)
        self.notifier = Notifier()
        self.audio = AudioPlayer(self.store, on_state=self._on_audio_state)

        self.window: Optional[Gtk.ApplicationWindow] = None
        self.webview: Optional[WebKit2.WebView] = None
        self.tray: Optional[CinnamonTray] = None
        self._start_minimized = False
        self._ready = False
        self._today_date: dt.date = dt.date.today()
        self._today_payload: Dict[str, Any] = self.prayers.build_day_payload(
            self._today_date, allow_network=False
        )
        self._fired_events: Set[str] = set()

    def do_command_line(self, command_line: Gio.ApplicationCommandLine) -> int:
        args = command_line.get_arguments()
        self._start_minimized = "--minimized" in args
        self.activate()
        return 0

    def do_activate(self) -> None:
        if self.window is not None:
            if not self._start_minimized:
                self.show_window()
            self._start_minimized = False
            return

        # Prefer dark GTK theme globally for titlebar & dialogs
        settings = Gtk.Settings.get_default()
        if settings:
            settings.set_property("gtk-application-prefer-dark-theme", True)

        self.window = Gtk.ApplicationWindow(application=self, title="ইবাদত — Ibadat")
        self.window.set_default_size(1240, 820)
        self.window.set_size_request(860, 580)
        self.window.set_position(Gtk.WindowPosition.CENTER)

        icon_path = ICONS_DIR / "ibadat.png"
        if icon_path.exists():
            try:
                self.window.set_icon_from_file(str(icon_path))
            except Exception:
                pass

        # WebKit2 setup with RPC script message handler
        ucc = WebKit2.UserContentManager()
        ucc.register_script_message_handler("ibadat")
        ucc.connect("script-message-received::ibadat", self._on_js_message)

        self.webview = WebKit2.WebView.new_with_user_content_manager(ucc)
        wk_settings = self.webview.get_settings()
        wk_settings.set_enable_javascript(True)
        wk_settings.set_allow_file_access_from_file_urls(True)
        wk_settings.set_allow_universal_access_from_file_urls(True)
        wk_settings.set_enable_smooth_scrolling(True)

        # Match obsidian background color to prevent any white flash on startup
        bg = Gdk.RGBA()
        bg.parse("#060709")
        self.webview.set_background_color(bg)

        index_uri = (UI_DIR / "index.html").resolve().as_uri()
        self.webview.load_uri(index_uri)

        self.window.add(self.webview)
        self.window.connect("delete-event", self._on_delete_event)
        self.window.connect("show", lambda *_: self._sync_tray_visibility(True))
        self.window.connect("hide", lambda *_: self._sync_tray_visibility(False))

        # Native Linux Mint Cinnamon panel tray with live countdown
        self.tray = CinnamonTray(
            on_toggle_window=self.toggle_window,
            on_navigate=self.navigate_to,
            on_test_adhan=lambda: self.audio.play_adhan("আজান (টেস্ট)"),
            on_stop_adhan=lambda: self.audio.stop(),
            on_quit=self.full_quit,
        )

        if not self._start_minimized:
            self.window.show_all()
        else:
            self.webview.show()
            self._sync_tray_visibility(False)
        self._start_minimized = False

        # Background network sync for today's Aladhan timings + Adhan audio check
        self._refresh_today_async()
        if not self.audio.adhan_status().get("has_mp3"):
            self.audio.download_adhan_async(self._on_adhan_downloaded)

        # 1-second live heartbeat for countdown, tray label, notifications & Adhan
        self._tick()
        GLib.timeout_add_seconds(1, self._tick)

    def _sync_tray_visibility(self, visible: bool) -> None:
        if self.tray:
            self.tray.set_window_visible(visible)

    def show_window(self) -> None:
        if self.window:
            self.window.show_all()
            self.window.present()
            self._sync_tray_visibility(True)

    def hide_window(self) -> None:
        if self.window:
            self.window.hide()
            self._sync_tray_visibility(False)

    def toggle_window(self) -> None:
        if not self.window:
            return
        if self.window.get_visible():
            self.hide_window()
        else:
            self.show_window()

    def navigate_to(self, view: str) -> None:
        self.show_window()
        self._emit_event("navigate", {"view": view})

    def _on_delete_event(self, _win: Gtk.Widget, _event: Gdk.Event) -> bool:
        if self.store.get_config().get("minimize_to_tray", True):
            self.hide_window()
            return True
        self.full_quit()
        return False

    def full_quit(self) -> None:
        try:
            self.audio.stop()
        except Exception:
            pass
        self.quit()

    # ---------------- Background Tasks ----------------
    def _refresh_today_async(self) -> None:
        def worker() -> None:
            payload = self.prayers.build_day_payload(dt.date.today(), allow_network=True)
            GLib.idle_add(self._apply_refreshed_today, payload)

        threading.Thread(target=worker, daemon=True).start()

    def _apply_refreshed_today(self, payload: Dict[str, Any]) -> bool:
        self._today_date = dt.date.today()
        self._today_payload = payload
        self._emit_event("prayer_day_updated", payload)
        return False

    def _on_adhan_downloaded(self, ok: bool, msg: str) -> None:
        if ok:
            GLib.idle_add(self._emit_event, "adhan_downloaded", {"ok": ok, "message": msg})

    def _on_audio_state(self, state: Dict[str, Any]) -> None:
        GLib.idle_add(self._emit_event, "audio_state", state)

    # ---------------- 1-Second Heartbeat ----------------
    def _tick(self) -> bool:
        now = dt.datetime.now()
        if now.date() != self._today_date:
            self._today_date = now.date()
            self._fired_events.clear()
            self._today_payload = self.prayers.build_day_payload(self._today_date, allow_network=False)
            self._refresh_today_async()
            self._emit_event("prayer_day_updated", self._today_payload)

        mins = self._today_payload.get("minutes", {})
        if not mins:
            return True

        live = self.prayers.compute_live_state(mins, now)
        self._today_payload["live"] = live
        self._emit_event("prayer_tick", live)

        # Update Cinnamon panel tray
        cfg = self.store.get_config()
        if self.tray:
            dist_bn = self._today_payload.get("district", {}).get("bn", "ফেনী")
            sp = self._today_payload.get("special", {})
            tooltip = (
                f"{APP_NAME_BN} ({dist_bn})\n"
                f"পরবর্তী: {live['next_bn']} — {live['next_time_bn']} (বাকি {live['countdown_bn']})\n"
                f"সেহরি শেষ: {sp.get('sehri_bn', '—')} | ইফতার: {sp.get('iftar_bn', '—')}"
            )
            header = f"পরবর্তী: {live['next_bn']} ({live['next_time_bn']}) • {live['countdown_bn']}"
            self.tray.update(
                label=live["tray_label"],
                tooltip=tooltip,
                header_text=header,
                show_label=bool(cfg.get("show_tray_countdown", True)),
            )

        # Check Adhan & notifications
        self._check_alerts(now, mins, cfg)
        return True

    def _check_alerts(self, now: dt.datetime, mins: Dict[str, int], cfg: Dict[str, Any]) -> None:
        now_min = now.hour * 60 + now.minute
        today_key = now.date().isoformat()
        pre_min = int(cfg.get("pre_reminder_minutes", 0) or 0)
        alerts_map = cfg.get("prayer_alerts", {})
        master_notify = bool(cfg.get("notifications_enabled", True))
        master_adhan = bool(cfg.get("adhan_enabled", True))

        for p in OBLIGATORY_PRAYERS:
            p_min = mins.get(p)
            if p_min is None:
                continue
            p_bn = PRAYER_META[p]["bn"]
            p_cfg = alerts_map.get(p, {"notify": True, "adhan": True})

            # Exact prayer start (fire once within the first 25 seconds of the minute)
            start_key = f"{today_key}|{p}|start"
            if now_min == p_min and now.second < 25 and start_key not in self._fired_events:
                self._fired_events.add(start_key)
                if master_notify and p_cfg.get("notify", True):
                    self.notifier.send(
                        f"{p_bn} এর ওয়াক্ত শুরু হয়েছে",
                        f"ইবাদত • এখন {p_bn}-এর নামাজের সময়।",
                        urgency="normal",
                    )
                if master_adhan and p_cfg.get("adhan", True):
                    self.audio.play_adhan(f"{p_bn}-এর আজান")

            # Pre-prayer reminder
            if pre_min > 0:
                rem_min = (p_min - pre_min) % 1440
                rem_key = f"{today_key}|{p}|pre{pre_min}"
                if now_min == rem_min and now.second < 25 and rem_key not in self._fired_events:
                    self._fired_events.add(rem_key)
                    if master_notify and p_cfg.get("notify", True):
                        self.notifier.send(
                            f"{p_bn} শুরু হতে {to_bn(pre_min)} মিনিট বাকি",
                            "নামাজের প্রস্তুতি ও ওজু করে নিন।",
                            urgency="low",
                        )

    # ---------------- JS <-> Python RPC ----------------
    def _eval_js(self, js: str) -> None:
        if not self.webview:
            return
        if hasattr(self.webview, "evaluate_javascript"):
            self.webview.evaluate_javascript(js, -1, None, None, None, None, None)
        else:
            self.webview.run_javascript(js, None, None, None)

    def _emit_event(self, event_name: str, payload: Any) -> None:
        if not self.webview or not self._ready:
            return
        js = f"window.__ibadatEvent && window.__ibadatEvent({json.dumps(event_name)}, {json.dumps(payload, ensure_ascii=False)});"
        self._eval_js(js)

    def _reply(self, req_id: int, ok: bool, data: Any) -> bool:
        if not self.webview:
            return False
        js = f"window.__ibadatResolve && window.__ibadatResolve({req_id}, {'true' if ok else 'false'}, {json.dumps(data, ensure_ascii=False)});"
        self._eval_js(js)
        return False

    def _on_js_message(self, _ucc: Any, js_result: Any) -> None:
        try:
            raw = js_result.get_js_value().to_string()
            msg = json.loads(raw)
        except Exception:
            return

        req_id = int(msg.get("id", 0))
        action = str(msg.get("action", ""))
        payload = msg.get("payload") or {}

        # Run potentially blocking API calls off the GTK main thread
        if action in ("get_surah", "get_prayer_day"):
            threading.Thread(
                target=self._handle_async, args=(req_id, action, payload), daemon=True
            ).start()
            return

        try:
            result = self._handle_sync(action, payload)
            self._reply(req_id, True, result)
        except Exception as exc:
            self._reply(req_id, False, str(exc))

    def _handle_async(self, req_id: int, action: str, payload: Dict[str, Any]) -> None:
        try:
            if action == "get_surah":
                res = self.quran.get_surah(
                    int(payload.get("number", 1)),
                    translation=payload.get("translation"),
                    reciter=payload.get("reciter"),
                )
            elif action == "get_prayer_day":
                date_str = payload.get("date")
                target = dt.date.fromisoformat(date_str) if date_str else dt.date.today()
                force = bool(payload.get("force_online", False))
                if force:
                    cfg = self.store.get_config()
                    key = self.prayers._cache_key(
                        target, str(cfg["district_id"]), int(cfg["method"]), int(cfg["school"])
                    )
                    # Let API refresh overwrite cache
                    self.store.set_cache("prayer_cache", key, {})
                res = self.prayers.build_day_payload(target, allow_network=True)
                if target == dt.date.today():
                    self._today_payload = res
            else:
                res = None
            GLib.idle_add(self._reply, req_id, True, res)
        except Exception as exc:
            GLib.idle_add(self._reply, req_id, False, str(exc))

    def _handle_sync(self, action: str, payload: Dict[str, Any]) -> Any:
        if action == "bootstrap":
            self._ready = True
            return {
                "config": self.store.get_config(),
                "districts": get_all_districts(),
                "surahs": self.quran.list_surahs(),
                "reciters": RECITERS,
                "translations": TRANSLATIONS,
                "duas": DUAS,
                "hadiths": HADITHS,
                "favorites": self.store.get_favorites(),
                "tasbih": self.store.get_tasbih_items(),
                "prayer_today": self._today_payload,
                "tracker_summary": self.store.get_tracker_summary(),
                "audio_state": self.audio.get_state(),
            }
        if action == "update_config":
            cfg = self.store.update_config(payload)
            if any(k in payload for k in ("district_id", "method", "school", "offsets", "hijri_offset")):
                self._today_payload = self.prayers.build_day_payload(dt.date.today(), allow_network=False)
                self._refresh_today_async()
            return cfg
        if action == "get_tracker_summary":
            return self.store.get_tracker_summary()
        if action == "set_tracker_status":
            self.store.set_tracker_status(
                str(payload["date"]), str(payload["prayer"]), str(payload["status"])
            )
            return self.store.get_tracker_summary()
        if action == "toggle_favorite":
            return self.store.toggle_favorite(str(payload["kind"]), str(payload["item_id"]))
        if action == "update_tasbih":
            if payload.get("play_click"):
                self.audio.play_click()
            return self.store.update_tasbih(
                str(payload["id"]),
                int(payload["count"]),
                int(payload["total"]),
                int(payload["target"]) if "target" in payload else None,
            )
        if action == "add_tasbih_item":
            return self.store.add_tasbih_item(
                str(payload.get("label_bn", "")),
                str(payload.get("arabic", "")),
                int(payload.get("target", 33)),
            )
        if action == "delete_tasbih_item":
            return self.store.delete_tasbih_item(str(payload["id"]))
        if action == "test_adhan":
            self.audio.play_adhan("আজান (টেস্ট)")
            return True
        if action == "play_quran":
            self.audio.play_quran(
                str(payload["url"]),
                {"title": str(payload.get("title", "কুরআন তেলাওয়াত")), "subtitle": str(payload.get("subtitle", ""))},
            )
            return True
        if action == "toggle_pause":
            self.audio.toggle_pause()
            return True
        if action == "stop_audio":
            self.audio.stop()
            return True
        if action == "seek_audio":
            self.audio.seek(float(payload.get("seconds", 0)))
            return True
        if action == "set_volume":
            self.audio.set_volume(float(payload.get("volume", 0.85)))
            return True
        if action == "get_audio_state":
            return self.audio.get_state()
        if action == "download_adhan":
            self.audio.download_adhan_async(self._on_adhan_downloaded)
            return True
        if action == "choose_custom_adhan":
            dialog = Gtk.FileChooserDialog(
                title="আজানের অডিও ফাইল নির্বাচন করুন",
                parent=self.window,
                action=Gtk.FileChooserAction.OPEN,
            )
            dialog.add_buttons(
                Gtk.STOCK_CANCEL,
                Gtk.ResponseType.CANCEL,
                Gtk.STOCK_OPEN,
                Gtk.ResponseType.OK,
            )
            filt = Gtk.FileFilter()
            filt.set_name("Audio Files (MP3, WAV, OGG, M4A)")
            for pat in ("*.mp3", "*.wav", "*.ogg", "*.m4a", "*.flac"):
                filt.add_pattern(pat)
            dialog.add_filter(filt)
            response = dialog.run()
            chosen = dialog.get_filename() if response == Gtk.ResponseType.OK else None
            dialog.destroy()
            if chosen:
                cfg = self.store.update_config({"custom_adhan_path": chosen})
                return {"ok": True, "config": cfg}
            return {"ok": False}
        if action == "get_cache_stats":
            return self.store.get_cache_stats()
        if action == "clear_cache":
            self.store.clear_cache()
            return True
        return None


def main() -> None:
    app = IbadatApp()
    exit_code = app.run(sys.argv)
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
