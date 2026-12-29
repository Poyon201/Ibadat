"""Native desktop notifications for Linux Mint Cinnamon using libnotify."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Optional

from .config import APP_NAME_BN, ICONS_DIR

try:
    import gi

    gi.require_version("Notify", "0.7")
    from gi.repository import Notify

    _HAS_NOTIFY = True
except Exception:
    _HAS_NOTIFY = False


class Notifier:
    """Sends rich desktop notifications with app icon."""

    def __init__(self) -> None:
        self._inited = False
        self.icon_path = str(ICONS_DIR / "ibadat.png")
        if _HAS_NOTIFY:
            try:
                Notify.init(APP_NAME_BN)
                self._inited = True
            except Exception:
                self._inited = False

    def send(self, title: str, body: str, urgency: str = "normal") -> None:
        icon = self.icon_path if Path(self.icon_path).exists() else "preferences-system-time"
        if self._inited:
            try:
                note = Notify.Notification.new(title, body, icon)
                if urgency == "critical":
                    note.set_urgency(Notify.Urgency.CRITICAL)
                elif urgency == "low":
                    note.set_urgency(Notify.Urgency.LOW)
                else:
                    note.set_urgency(Notify.Urgency.NORMAL)
                note.set_timeout(10000)
                note.show()
                return
            except Exception:
                pass

        if shutil.which("notify-send"):
            try:
                subprocess.Popen(
                    ["notify-send", "-a", APP_NAME_BN, "-i", icon, title, body],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            except Exception:
                pass
