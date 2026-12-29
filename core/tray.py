"""Native Linux Mint Cinnamon panel tray icon using XApp.StatusIcon with live countdown."""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Optional

from .config import APP_NAME_BN, ICONS_DIR

try:
    import gi

    gi.require_version("Gtk", "3.0")
    gi.require_version("XApp", "1.0")
    from gi.repository import Gtk, XApp

    _HAS_XAPP = True
except Exception:
    _HAS_XAPP = False


class CinnamonTray:
    """Shows Ibadat icon + live Bengali prayer countdown directly in the Cinnamon panel."""

    def __init__(
        self,
        on_toggle_window: Callable[[], None],
        on_navigate: Callable[[str], None],
        on_test_adhan: Callable[[], None],
        on_stop_adhan: Callable[[], None],
        on_quit: Callable[[], None],
    ) -> None:
        self.on_toggle_window = on_toggle_window
        self.on_navigate = on_navigate
        self.on_test_adhan = on_test_adhan
        self.on_stop_adhan = on_stop_adhan
        self.on_quit = on_quit
        self._icon = None
        self._menu_header = None
        self._menu_toggle = None
        self._menu_visible = True

        if not _HAS_XAPP:
            return

        self._icon = XApp.StatusIcon()
        self._icon.set_name("ibadat")

        tray_png = ICONS_DIR / "ibadat-tray.png"
        app_png = ICONS_DIR / "ibadat.png"
        if tray_png.exists():
            self._icon.set_icon_name(str(tray_png))
        elif app_png.exists():
            self._icon.set_icon_name(str(app_png))
        else:
            self._icon.set_icon_name("preferences-system-time")

        self._icon.set_tooltip_text(APP_NAME_BN)
        self._icon.set_visible(True)
        self._icon.connect("activate", self._on_activate)

        self._build_menu()

    def _build_menu(self) -> None:
        if not self._icon:
            return
        menu = Gtk.Menu()

        self._menu_header = Gtk.MenuItem(label="ইবাদত — লোড হচ্ছে...")
        self._menu_header.set_sensitive(False)
        menu.append(self._menu_header)
        menu.append(Gtk.SeparatorMenuItem())

        self._menu_toggle = Gtk.MenuItem(label="ইবাদত উইন্ডো লুকান")
        self._menu_toggle.connect("activate", lambda *_: self.on_toggle_window())
        menu.append(self._menu_toggle)

        for label, tab in [
            ("নামাজের সময়সূচি", "prayers"),
            ("আল-কুরআন", "quran"),
            ("দোয়া ও হাদীস", "duas"),
            ("ডিজিটাল তাসবীহ", "tasbih"),
            ("নামাজ ট্র্যাকার", "tracker"),
            ("সেটিংস", "settings"),
        ]:
            item = Gtk.MenuItem(label=label)
            item.connect("activate", lambda _w, t=tab: self.on_navigate(t))
            menu.append(item)

        menu.append(Gtk.SeparatorMenuItem())

        test_item = Gtk.MenuItem(label="আজান শুনুন (টেস্ট)")
        test_item.connect("activate", lambda *_: self.on_test_adhan())
        menu.append(test_item)

        stop_item = Gtk.MenuItem(label="আজান / অডিও থামান")
        stop_item.connect("activate", lambda *_: self.on_stop_adhan())
        menu.append(stop_item)

        menu.append(Gtk.SeparatorMenuItem())

        quit_item = Gtk.MenuItem(label="সম্পূর্ণ বন্ধ করুন")
        quit_item.connect("activate", lambda *_: self.on_quit())
        menu.append(quit_item)

        menu.show_all()
        self._icon.set_secondary_menu(menu)

    def _on_activate(self, _icon: object, button: int, _time: int) -> None:
        if button == 1:
            self.on_toggle_window()

    def set_window_visible(self, visible: bool) -> None:
        self._menu_visible = visible
        if self._menu_toggle:
            self._menu_toggle.set_label("ইবাদত উইন্ডো লুকান" if visible else "ইবাদত উইন্ডো খুলুন")

    def update(self, label: str, tooltip: str, header_text: str, show_label: bool = True) -> None:
        if not self._icon:
            return
        try:
            self._icon.set_label(label if show_label else "")
            self._icon.set_tooltip_text(tooltip)
            if self._menu_header:
                self._menu_header.set_label(header_text)
        except Exception:
            pass
