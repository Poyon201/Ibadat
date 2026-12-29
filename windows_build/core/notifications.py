"""Windows & cross-platform desktop notifications using plyer."""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Optional

from .paths import ICONS_DIR, IS_WINDOWS

try:
    from plyer import notification as plyer_notification

    _HAS_PLYER = True
except Exception:
    plyer_notification = None  # type: ignore[assignment]
    _HAS_PLYER = False


class PlyerNotifier:
    """Sends native Windows toast/balloon notifications using plyer."""

    def __init__(self, fallback_cb: Optional[Callable[[str, str], None]] = None) -> None:
        self.fallback_cb = fallback_cb
        ico = ICONS_DIR / ("ibadat.ico" if IS_WINDOWS else "ibadat.png")
        self.icon_path = str(ico) if ico.exists() else ""

    def send(self, title: str, message: str, timeout: int = 10) -> None:
        if _HAS_PLYER and plyer_notification is not None:
            try:
                kwargs = {
                    "title": title,
                    "message": message,
                    "app_name": "ইবাদত (Ibadat)",
                    "timeout": timeout,
                }
                if self.icon_path and Path(self.icon_path).exists():
                    kwargs["app_icon"] = self.icon_path
                plyer_notification.notify(**kwargs)
                return
            except Exception:
                pass

        if self.fallback_cb:
            try:
                self.fallback_cb(title, message)
            except Exception:
                pass
