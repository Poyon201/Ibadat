"""Windows/cross-platform system tray icon using pystray and Pillow."""

from __future__ import annotations

import threading
from typing import Callable, Optional

from .paths import ICONS_DIR

try:
    import pystray
    from PIL import Image, ImageDraw

    _HAS_PYSTRAY = True
except Exception:
    pystray = None  # type: ignore[assignment]
    Image = None  # type: ignore[assignment]
    ImageDraw = None  # type: ignore[assignment]
    _HAS_PYSTRAY = False


class WindowsTray:
    """Runs a pystray system tray icon with live prayer countdown tooltip & menu."""

    def __init__(
        self,
        on_toggle_window: Callable[[], None],
        on_navigate: Callable[[str], None],
        on_test_adhan: Callable[[], None],
        on_stop_audio: Callable[[], None],
        on_quit: Callable[[], None],
    ) -> None:
        self.on_toggle_window = on_toggle_window
        self.on_navigate = on_navigate
        self.on_test_adhan = on_test_adhan
        self.on_stop_audio = on_stop_audio
        self.on_quit = on_quit
        self._icon: Optional[object] = None
        self._next_label = "ইবাদত — লোড হচ্ছে..."

    def _load_image(self):
        for name in ("ibadat-tray.png", "ibadat.png"):
            p = ICONS_DIR / name
            if p.exists():
                try:
                    return Image.open(p).convert("RGBA").resize((64, 64))
                except Exception:
                    pass
        # Minimal fallback gold circle icon
        img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.ellipse([6, 6, 58, 58], fill=(212, 175, 55, 255))
        return img

    def start(self) -> None:
        if not _HAS_PYSTRAY:
            return

        def make_menu():
            return pystray.Menu(
                pystray.MenuItem(lambda _item: self._next_label, lambda _i, _m: self.on_toggle_window(), default=True),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("ইবাদত খুলুন / লুকান", lambda _i, _m: self.on_toggle_window()),
                pystray.MenuItem("নামাজের সময়সূচি", lambda _i, _m: self.on_navigate("prayers")),
                pystray.MenuItem("আল-কুরআন", lambda _i, _m: self.on_navigate("quran")),
                pystray.MenuItem("দোয়া ও হাদীস", lambda _i, _m: self.on_navigate("duas")),
                pystray.MenuItem("ডিজিটাল তাসবীহ", lambda _i, _m: self.on_navigate("tasbih")),
                pystray.MenuItem("নামাজ ট্র্যাকার", lambda _i, _m: self.on_navigate("tracker")),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("আজান শুনুন (টেস্ট)", lambda _i, _m: self.on_test_adhan()),
                pystray.MenuItem("অডিও থামান", lambda _i, _m: self.on_stop_audio()),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("সম্পূর্ণ বন্ধ করুন", lambda _i, _m: self.on_quit()),
            )

        self._icon = pystray.Icon("ibadat", self._load_image(), "ইবাদত (Ibadat)", make_menu())
        threading.Thread(target=self._icon.run, daemon=True).start()

    def update(self, tooltip: str, menu_label: str) -> None:
        self._next_label = menu_label
        if self._icon is not None:
            try:
                self._icon.title = tooltip[:127]  # Windows tooltip length limit
            except Exception:
                pass

    def notify(self, title: str, message: str) -> None:
        if self._icon is not None:
            try:
                self._icon.notify(message, title)
            except Exception:
                pass

    def stop(self) -> None:
        if self._icon is not None:
            try:
                self._icon.stop()
            except Exception:
                pass
            self._icon = None
