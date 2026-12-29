"""Custom QPainter widgets for Ibadat PyQt6 desktop app."""

from __future__ import annotations

import datetime as dt
import math
from typing import Any, Dict, List

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QBrush, QColor, QFont, QLinearGradient, QPainter, QPen, QPolygonF, QRadialGradient
from PyQt6.QtWidgets import QWidget

from core.utils import to_bn

BN_WEEKDAYS_SHORT = ["সোম", "মঙ্গল", "বুধ", "বৃহ", "শুক্র", "শনি", "রবি"]


class QiblaCompassWidget(QWidget):
    """Sleek dark-gold Qibla compass pointing to Makkah."""

    def __init__(self, size: int = 160, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._bearing = 278.6
        self.setFixedSize(size, size)

    def set_bearing(self, deg: float) -> None:
        self._bearing = float(deg)
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        cx, cy = w / 2.0, h / 2.0
        r = min(w, h) / 2.0 - 6

        # Outer dark dial
        p.setBrush(QColor("#0a0c10"))
        p.setPen(QPen(QColor(212, 175, 55, 110), 1.6))
        p.drawEllipse(QPointF(cx, cy), r, r)

        # Inner dashed ring
        dash_pen = QPen(QColor(212, 175, 55, 45), 1.0, Qt.PenStyle.DashLine)
        p.setPen(dash_pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(cx, cy), r * 0.80, r * 0.80)

        # Cardinal labels
        font = QFont()
        font.setPointSize(max(7, int(r * 0.14)))
        font.setBold(True)
        p.setFont(font)
        p.setPen(QColor("#edd078"))
        p.drawText(QRectF(cx - 20, cy - r + 4, 40, 20), Qt.AlignmentFlag.AlignCenter, "উ")
        p.setPen(QColor("#7d786d"))
        p.drawText(QRectF(cx + r - 24, cy - 10, 20, 20), Qt.AlignmentFlag.AlignCenter, "পূ")
        p.drawText(QRectF(cx - 20, cy + r - 22, 40, 20), Qt.AlignmentFlag.AlignCenter, "দ")
        p.drawText(QRectF(cx - r + 4, cy - 10, 20, 20), Qt.AlignmentFlag.AlignCenter, "প")

        # Rotating gold needle
        p.save()
        p.translate(cx, cy)
        p.rotate(self._bearing)
        north_tip = QPolygonF([
            QPointF(0, -r * 0.68),
            QPointF(r * 0.10, 0),
            QPointF(0, -r * 0.10),
            QPointF(-r * 0.10, 0),
        ])
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#edd078"))
        p.drawPolygon(north_tip)

        south_tip = QPolygonF([
            QPointF(0, r * 0.56),
            QPointF(r * 0.08, 0),
            QPointF(0, r * 0.08),
            QPointF(-r * 0.08, 0),
        ])
        p.setBrush(QColor(255, 255, 255, 45))
        p.drawPolygon(south_tip)
        p.restore()

        # Center hub
        p.setBrush(QColor("#d4af37"))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(cx, cy), r * 0.085, r * 0.085)


class TasbihDialWidget(QWidget):
    """Interactive circular gold-ring Digital Tasbih counter."""

    clicked = pyqtSignal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._count = 0
        self._target = 33
        self._pulse = 0.0
        self.setFixedSize(250, 250)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._timer = QTimer(self)
        self._timer.setInterval(25)
        self._timer.timeout.connect(self._step_pulse)

    def set_values(self, count: int, target: int) -> None:
        self._count = count
        self._target = target
        self.update()

    def trigger_pulse(self) -> None:
        self._pulse = 1.0
        self._timer.start()
        self.update()

    def _step_pulse(self) -> None:
        self._pulse = max(0.0, self._pulse - 0.09)
        if self._pulse <= 0.0:
            self._timer.stop()
        self.update()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.trigger_pulse()
            self.clicked.emit()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        cx, cy = w / 2.0, h / 2.0
        r = min(w, h) / 2.0 - 16

        # Outer pulse halo
        if self._pulse > 0:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(212, 175, 55, int(60 * self._pulse)))
            p.drawEllipse(QPointF(cx, cy), r + 14 * (1 - self._pulse * 0.4), r + 14 * (1 - self._pulse * 0.4))

        # Obsidian radial disk
        grad = QRadialGradient(cx - 24, cy - 28, r * 1.2)
        grad.setColorAt(0, QColor("#1c202a"))
        grad.setColorAt(1, QColor("#090b0f"))
        p.setBrush(QBrush(grad))
        p.setPen(QPen(QColor(212, 175, 55, 65), 1.2))
        p.drawEllipse(QPointF(cx, cy), r - 5, r - 5)

        # Track ring
        arc_rect = QRectF(cx - r, cy - r, r * 2, r * 2)
        p.setPen(QPen(QColor(255, 255, 255, 20), 7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(arc_rect, 0, 360 * 16)

        # Gold progress arc
        pct = min(1.0, self._count / self._target) if self._target > 0 else ((self._count % 100) / 100.0)
        if pct > 0:
            p.setPen(QPen(QColor("#edd078"), 7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawArc(arc_rect, 90 * 16, int(-pct * 360 * 16))

        # Count number
        cf = QFont()
        cf.setPointSize(38)
        cf.setBold(True)
        p.setFont(cf)
        p.setPen(QColor("#edd078"))
        p.drawText(QRectF(cx - 90, cy - 42, 180, 62), Qt.AlignmentFlag.AlignCenter, to_bn(self._count))

        # Target & hint
        tf = QFont()
        tf.setPointSize(11)
        p.setFont(tf)
        p.setPen(QColor("#a39e92"))
        tlabel = f"লক্ষ্য: {to_bn(self._target)}" if self._target > 0 else "অসীম গণনা"
        p.drawText(QRectF(cx - 80, cy + 20, 160, 24), Qt.AlignmentFlag.AlignCenter, tlabel)

        hf = QFont()
        hf.setPointSize(9)
        p.setFont(hf)
        p.setPen(QColor("#6c685f"))
        p.drawText(QRectF(cx - 85, cy + 44, 170, 22), Qt.AlignmentFlag.AlignCenter, "গণনা করতে ক্লিক করুন")


class WeeklyBarsWidget(QWidget):
    """Minimalist 7-day gold bar chart for Prayer Tracker."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._bars: List[Dict[str, Any]] = []
        self.setMinimumHeight(170)

    def set_bars(self, bars: List[Dict[str, Any]]) -> None:
        self._bars = bars
        self.update()

    def paintEvent(self, _event) -> None:
        if not self._bars:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        n = len(self._bars)
        slot = w / max(1, n)
        bar_w = min(32.0, slot * 0.56)
        top_pad = 24.0
        bot_pad = 28.0
        max_h = max(20.0, h - top_pad - bot_pad)

        font_num = QFont()
        font_num.setPointSize(9)
        font_num.setBold(True)
        font_day = QFont()
        font_day.setPointSize(9)

        for i, b in enumerate(self._bars):
            cx = slot * i + slot / 2.0
            x = cx - bar_w / 2.0
            done = int(b.get("done", 0))
            # Track
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 16))
            p.drawRoundedRect(QRectF(x, top_pad, bar_w, max_h), 6, 6)
            # Fill
            fh = (done / 5.0) * max_h
            if fh > 0:
                grad = QLinearGradient(x, top_pad + max_h - fh, x, top_pad + max_h)
                grad.setColorAt(0, QColor("#edd078"))
                grad.setColorAt(1, QColor("#9c7f24"))
                p.setBrush(QBrush(grad))
                p.drawRoundedRect(QRectF(x, top_pad + max_h - fh, bar_w, fh), 6, 6)

            p.setFont(font_num)
            p.setPen(QColor("#edd078"))
            p.drawText(QRectF(cx - 18, 2, 36, 18), Qt.AlignmentFlag.AlignCenter, to_bn(done))

            p.setFont(font_day)
            p.setPen(QColor("#a39e92"))
            wd = BN_WEEKDAYS_SHORT[int(b.get("weekday", 0)) % 7]
            p.drawText(QRectF(cx - 24, h - 22, 48, 20), Qt.AlignmentFlag.AlignCenter, wd)


class HeatmapWidget(QWidget):
    """30-day prayer consistency grid."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._month_map: Dict[str, Dict[str, str]] = {}
        self.setMinimumHeight(112)

    def set_month_map(self, month_map: Dict[str, Dict[str, str]]) -> None:
        self._month_map = month_map
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        cols, rows = 10, 3
        gap = 6
        cw = (w - gap * (cols - 1)) / cols
        ch = min(cw, (h - gap * (rows - 1)) / rows)
        today = dt.date.today()
        obligatory = ("Fajr", "Dhuhr", "Asr", "Maghrib", "Isha")

        font = QFont()
        font.setPointSize(8)
        p.setFont(font)

        for idx in range(30):
            d = today - dt.timedelta(days=29 - idx)
            dm = self._month_map.get(d.isoformat(), {})
            cnt = sum(1 for pr in obligatory if dm.get(pr) in ("done", "jamaah"))
            r_i, c_i = divmod(idx, cols)
            rect = QRectF(c_i * (cw + gap), r_i * (ch + gap), cw, ch)
            if cnt == 0:
                bg, fg = QColor(255, 255, 255, 12), QColor("#7c776c")
            elif cnt <= 2:
                bg, fg = QColor(212, 175, 55, 55), QColor("#edd078")
            elif cnt <= 4:
                bg, fg = QColor(212, 175, 55, 115), QColor("#ffffff")
            else:
                bg, fg = QColor(52, 184, 132, 125), QColor("#ffffff")
            p.setPen(QPen(QColor(255, 255, 255, 18), 0.8))
            p.setBrush(bg)
            p.drawRoundedRect(rect, 6, 6)
            p.setPen(fg)
            p.drawText(rect, Qt.AlignmentFlag.AlignCenter, to_bn(d.day))
