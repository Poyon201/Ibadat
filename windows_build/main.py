#!/usr/bin/env python3
"""
Ibadat (ইবাদত) — Cross-platform Windows-compatible Islamic Desktop App.
Built with PyQt6, pystray, plyer, and pygame.
"""

from __future__ import annotations

import datetime as dt
import sys
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

# Ensure local modules resolve cleanly when launched from anywhere
_BASE_DIR = Path(__file__).resolve().parent
if str(_BASE_DIR) not in sys.path:
    sys.path.insert(0, str(_BASE_DIR))

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QAction, QFont, QIcon, QKeySequence, QPixmap, QShortcut
from PyQt6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from core.audio import PygameAudioPlayer
from core.config import APP_NAME_BN, ConfigStore
from core.content import DUAS, HADITHS
from core.districts import get_all_districts
from core.notifications import PlyerNotifier
from core.paths import ICONS_DIR, IS_WINDOWS
from core.prayers import OBLIGATORY_PRAYERS, PRAYER_META, PrayerService
from core.quran import RECITERS, TRANSLATIONS, QuranService
from core.tray import WindowsTray
from core.utils import to_bn
from styles import QSS_THEME
from widgets import HeatmapWidget, QiblaCompassWidget, TasbihDialWidget, WeeklyBarsWidget

VIEW_KEYS = ["dashboard", "prayers", "quran", "duas", "tasbih", "tracker", "settings"]


def make_card(obj_name: str = "card", margins: int = 16, spacing: int = 10) -> tuple[QFrame, QVBoxLayout]:
    frame = QFrame()
    frame.setObjectName(obj_name)
    lay = QVBoxLayout(frame)
    lay.setContentsMargins(margins, margins, margins, margins)
    lay.setSpacing(spacing)
    return frame, lay


def wrap_scroll(content: QWidget) -> QScrollArea:
    sa = QScrollArea()
    sa.setWidgetResizable(True)
    sa.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    sa.setWidget(content)
    return sa


def clear_layout(lay) -> None:
    while lay.count():
        item = lay.takeAt(0)
        w = item.widget()
        if w is not None:
            w.deleteLater()
        elif item.layout() is not None:
            clear_layout(item.layout())


class IbadatWindow(QMainWindow):
    sig_toggle_window = pyqtSignal()
    sig_navigate = pyqtSignal(str)
    sig_prayer_loaded = pyqtSignal(object, int)
    sig_surah_loaded = pyqtSignal(object)
    sig_audio_state = pyqtSignal(object)
    sig_adhan_downloaded = pyqtSignal(bool, str)
    sig_quit = pyqtSignal()

    def __init__(self, start_minimized: bool = False) -> None:
        super().__init__()
        self.store = ConfigStore()
        self.prayers = PrayerService(self.store)
        self.quran = QuranService(self.store)
        self.audio = PygameAudioPlayer(self.store, on_state=lambda s: self.sig_audio_state.emit(s))
        self.tray = WindowsTray(
            on_toggle_window=lambda: self.sig_toggle_window.emit(),
            on_navigate=lambda v: self.sig_navigate.emit(v),
            on_test_adhan=lambda: self.audio.play_adhan("আজান (টেস্ট)"),
            on_stop_audio=lambda: self.audio.stop(),
            on_quit=lambda: self.sig_quit.emit(),
        )
        self.notifier = PlyerNotifier(fallback_cb=self.tray.notify)

        self._today_date = dt.date.today()
        self._today_payload = self.prayers.build_day_payload(self._today_date, allow_network=False)
        self._viewed_payload = self._today_payload
        self._prayer_offset = 0
        self._tracker_date = dt.date.today()
        self._fired_events: Set[str] = set()
        self._force_quit = False
        self._current_view = "dashboard"
        self._quran_filter = "all"
        self._content_mode = "dua"
        self._content_cat = "সব"
        self._current_surah: Optional[Dict[str, Any]] = None
        self._active_tasbih_id = "subhanallah"

        self.setWindowTitle("ইবাদত — Ibadat")
        self.resize(1220, 800)
        self.setMinimumSize(940, 640)
        self._set_app_icon()

        # Connect thread-safe signals
        self.sig_toggle_window.connect(self._toggle_window)
        self.sig_navigate.connect(self._navigate_from_tray)
        self.sig_prayer_loaded.connect(self._on_prayer_loaded)
        self.sig_surah_loaded.connect(self._render_surah_reader)
        self.sig_audio_state.connect(self._on_audio_state)
        self.sig_adhan_downloaded.connect(self._on_adhan_downloaded)
        self.sig_quit.connect(self._full_quit)

        self._build_shell()
        self._render_all_initial()

        # Spacebar shortcut for Tasbih
        sc = QShortcut(QKeySequence("Space"), self)
        sc.activated.connect(self._on_space_pressed)

        # Start system tray
        self.tray.start()

        # Background network refresh for today's Aladhan prayer times
        self._fetch_prayer_async(0, force_online=False)
        if not self.audio.adhan_status().get("has_mp3"):
            self.audio.download_adhan_async(lambda ok, msg: self.sig_adhan_downloaded.emit(ok, msg))

        # 1-second heartbeat
        self._tick()
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

        if not start_minimized:
            self.show()

    def _set_app_icon(self) -> None:
        for name in ("ibadat.ico", "ibadat.png"):
            p = ICONS_DIR / name
            if p.exists():
                self.setWindowIcon(QIcon(str(p)))
                break

    # ================= Shell & Sidebar =================
    def _build_shell(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        outer.addLayout(body, 1)

        # Sidebar
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(234)
        sb_lay = QVBoxLayout(sidebar)
        sb_lay.setContentsMargins(14, 20, 14, 16)
        sb_lay.setSpacing(6)

        brand = QHBoxLayout()
        brand.setSpacing(11)
        icon_lbl = QLabel()
        p_icon = ICONS_DIR / "ibadat-128.png"
        if p_icon.exists():
            icon_lbl.setPixmap(QPixmap(str(p_icon)).scaled(42, 42, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        brand.addWidget(icon_lbl)
        bt = QVBoxLayout()
        bt.setSpacing(0)
        t1 = QLabel("ইবাদত")
        t1.setObjectName("brandTitle")
        t2 = QLabel("IBADAT")
        t2.setObjectName("brandSub")
        bt.addWidget(t1)
        bt.addWidget(t2)
        brand.addLayout(bt, 1)
        sb_lay.addLayout(brand)
        sb_lay.addSpacing(14)

        self._nav_group = QButtonGroup(self)
        self._nav_group.setExclusive(True)
        self._nav_btns: Dict[str, QPushButton] = {}
        nav_items = [
            ("dashboard", "⌂  ড্যাশবোর্ড"),
            ("prayers", "◔  নামাজের সময়সূচি"),
            ("quran", "▤  আল-কুরআন"),
            ("duas", "✦  দোয়া ও হাদীস"),
            ("tasbih", "◉  ডিজিটাল তাসবীহ"),
            ("tracker", "☑  নামাজ ট্র্যাকার"),
            ("settings", "⚙  সেটিংস"),
        ]
        for key, label in nav_items:
            btn = QPushButton(label)
            btn.setObjectName("navBtn")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _c, k=key: self.switch_view(k))
            self._nav_group.addButton(btn)
            self._nav_btns[key] = btn
            sb_lay.addWidget(btn)
        self._nav_btns["dashboard"].setChecked(True)

        sb_lay.addStretch(1)

        mini, m_lay = make_card("miniPrayer", margins=12, spacing=3)
        self._sb_dist = QLabel("পরবর্তী ওয়াক্ত • ফেনী")
        self._sb_dist.setObjectName("muted")
        self._sb_next_name = QLabel("—")
        self._sb_next_name.setStyleSheet("color:#edd078;font-size:14px;font-weight:700;")
        self._sb_countdown = QLabel("০০:০০:০০")
        self._sb_countdown.setStyleSheet("color:#f4f0e6;font-size:19px;font-weight:700;")
        m_lay.addWidget(self._sb_dist)
        m_lay.addWidget(self._sb_next_name)
        m_lay.addWidget(self._sb_countdown)
        sb_lay.addWidget(mini)

        qrow = QHBoxLayout()
        qrow.setSpacing(6)
        b_test = QPushButton("♪ আজান")
        b_test.clicked.connect(lambda: self.audio.play_adhan("আজান (টেস্ট)"))
        b_stop = QPushButton("■ থামান")
        b_stop.clicked.connect(lambda: self.audio.stop())
        qrow.addWidget(b_test)
        qrow.addWidget(b_stop)
        sb_lay.addLayout(qrow)

        body.addWidget(sidebar)

        # Stacked Views
        self._stack = QStackedWidget()
        body.addWidget(self._stack, 1)

        self._stack.addWidget(wrap_scroll(self._build_dashboard_view()))
        self._stack.addWidget(wrap_scroll(self._build_prayers_view()))
        self._stack.addWidget(self._build_quran_view())
        self._stack.addWidget(self._build_duas_view())
        self._stack.addWidget(wrap_scroll(self._build_tasbih_view()))
        self._stack.addWidget(wrap_scroll(self._build_tracker_view()))
        self._stack.addWidget(wrap_scroll(self._build_settings_view()))

        # Bottom Sticky Audio Bar
        self._audio_bar = QFrame()
        self._audio_bar.setObjectName("audioBar")
        self._audio_bar.setFixedHeight(58)
        ab = QHBoxLayout(self._audio_bar)
        ab.setContentsMargins(20, 8, 20, 8)
        ab.setSpacing(14)
        self._ab_play = QPushButton("❚❚")
        self._ab_play.setObjectName("goldBtn")
        self._ab_play.setFixedWidth(44)
        self._ab_play.clicked.connect(self.audio.toggle_pause)
        ab_meta = QVBoxLayout()
        ab_meta.setSpacing(0)
        self._ab_title = QLabel("—")
        self._ab_title.setStyleSheet("color:#edd078;font-weight:700;")
        self._ab_sub = QLabel("")
        self._ab_sub.setObjectName("muted")
        ab_meta.addWidget(self._ab_title)
        ab_meta.addWidget(self._ab_sub)
        self._ab_vol = QSlider(Qt.Orientation.Horizontal)
        self._ab_vol.setRange(0, 100)
        self._ab_vol.setFixedWidth(120)
        self._ab_vol.setValue(int(float(self.store.get_config().get("volume", 0.85)) * 100))
        self._ab_vol.valueChanged.connect(lambda v: self.audio.set_volume(v / 100.0))
        ab_stop = QPushButton("■")
        ab_stop.setFixedWidth(40)
        ab_stop.clicked.connect(self.audio.stop)

        ab.addWidget(self._ab_play)
        ab.addLayout(ab_meta, 1)
        ab.addWidget(QLabel("🔊"))
        ab.addWidget(self._ab_vol)
        ab.addWidget(ab_stop)
        self._audio_bar.hide()
        outer.addWidget(self._audio_bar)

    def switch_view(self, key: str) -> None:
        if key not in VIEW_KEYS:
            return
        self._current_view = key
        self._nav_btns[key].setChecked(True)
        self._stack.setCurrentIndex(VIEW_KEYS.index(key))
        if key == "tracker":
            self._render_tracker()
        elif key == "settings":
            self._refresh_settings_ui()
        elif key == "prayers":
            self._render_prayers_view()

    # ================= 1. Dashboard =================
    def _build_dashboard_view(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(26, 22, 26, 26)
        lay.setSpacing(16)

        # Header
        hdr = QHBoxLayout()
        tl = QVBoxLayout()
        tl.setSpacing(2)
        h_title = QLabel("আসসালামু আলাইকুম")
        h_title.setObjectName("pageTitle")
        self._dash_date_line = QLabel("—")
        self._dash_date_line.setObjectName("pageSub")
        tl.addWidget(h_title)
        tl.addWidget(self._dash_date_line)
        hdr.addLayout(tl, 1)
        self._dash_dist_btn = QPushButton("📍 ফেনী")
        self._dash_dist_btn.clicked.connect(lambda: self.switch_view("settings"))
        self._dash_src_lbl = QLabel("অফলাইন হিসাব")
        self._dash_src_lbl.setStyleSheet("padding:6px 12px;border-radius:12px;background:rgba(212,175,55,0.12);color:#edd078;border:1px solid rgba(212,175,55,0.28);font-size:12px;")
        hdr.addWidget(self._dash_dist_btn)
        hdr.addWidget(self._dash_src_lbl)
        lay.addLayout(hdr)

        # Prohibited warning banner
        self._dash_prohib_banner, pbl = make_card("prohibitedBanner", margins=12, spacing=0)
        self._dash_prohib_txt = QLabel("")
        self._dash_prohib_txt.setStyleSheet("color:#f3a4a4;font-weight:600;")
        pbl.addWidget(self._dash_prohib_txt)
        self._dash_prohib_banner.hide()
        lay.addWidget(self._dash_prohib_banner)

        # Hero Card
        hero, hl = make_card("heroCard", margins=24, spacing=12)
        htop = QHBoxLayout()
        hleft = QVBoxLayout()
        hleft.setSpacing(4)
        self._hero_current = QLabel("✦ পরবর্তী নামাজ")
        self._hero_current.setStyleSheet("color:#edd078;font-size:12.5px;")
        hname_row = QHBoxLayout()
        self._hero_next_bn = QLabel("—")
        self._hero_next_bn.setObjectName("heroName")
        self._hero_next_ar = QLabel("")
        self._hero_next_ar.setObjectName("heroArabic")
        hname_row.addWidget(self._hero_next_bn)
        hname_row.addSpacing(12)
        hname_row.addWidget(self._hero_next_ar)
        hname_row.addStretch(1)
        self._hero_meta = QLabel("")
        self._hero_meta.setObjectName("pageSub")
        hleft.addWidget(self._hero_current)
        hleft.addLayout(hname_row)
        hleft.addWidget(self._hero_meta)

        hright = QVBoxLayout()
        hright.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        cl = QLabel("বাকি সময়")
        cl.setObjectName("muted")
        cl.setAlignment(Qt.AlignmentFlag.AlignRight)
        self._hero_countdown = QLabel("০০:০০:০০")
        self._hero_countdown.setObjectName("heroCountdown")
        hright.addWidget(cl)
        hright.addWidget(self._hero_countdown)

        htop.addLayout(hleft, 1)
        htop.addLayout(hright)
        hl.addLayout(htop)

        self._hero_progress = QProgressBar()
        self._hero_progress.setTextVisible(False)
        self._hero_progress.setRange(0, 1000)
        hl.addWidget(self._hero_progress)
        lay.addWidget(hero)

        # 4 Special Tiles
        strip = QGridLayout()
        strip.setSpacing(12)
        self._dash_tiles: Dict[str, tuple[QLabel, QLabel]] = {}
        for idx, (key, title) in enumerate([
            ("sehri", "সেহরির শেষ সময়"),
            ("iftar", "ইফতারের সময়"),
            ("sunrise", "সূর্যোদয় ও ইশরাক"),
            ("tahajjud", "তাহাজ্জুদ (উত্তম সময়)"),
        ]):
            tf, tl2 = make_card("statTile", margins=14, spacing=3)
            l_top = QLabel(title)
            l_top.setObjectName("muted")
            l_val = QLabel("—")
            l_val.setObjectName("tileValue")
            l_sub = QLabel("")
            l_sub.setStyleSheet("color:#d4af37;font-size:11.5px;")
            tl2.addWidget(l_top)
            tl2.addWidget(l_val)
            tl2.addWidget(l_sub)
            strip.addWidget(tf, 0, idx)
            self._dash_tiles[key] = (l_val, l_sub)
        lay.addLayout(strip)

        # Main 2-column grid
        grid = QHBoxLayout()
        grid.setSpacing(16)

        # Left: 5 prayers
        p_card, p_lay = make_card("card", margins=18, spacing=10)
        pr_hdr = QHBoxLayout()
        pt = QLabel("আজকের ৫ ওয়াক্ত নামাজ")
        pt.setObjectName("sectionTitle")
        btn_more = QPushButton("বিস্তারিত")
        btn_more.clicked.connect(lambda: self.switch_view("prayers"))
        pr_hdr.addWidget(pt, 1)
        pr_hdr.addWidget(btn_more)
        p_lay.addLayout(pr_hdr)
        self._dash_prayers_lay = QVBoxLayout()
        self._dash_prayers_lay.setSpacing(8)
        p_lay.addLayout(self._dash_prayers_lay)
        p_lay.addStretch(1)
        grid.addWidget(p_card, 3)

        # Right: Daily Hadith + Qibla
        rcol = QVBoxLayout()
        rcol.setSpacing(16)

        hc, hl2 = make_card("card", margins=18, spacing=8)
        hh = QHBoxLayout()
        ht = QLabel("আজকের সহীহ হাদীস")
        ht.setObjectName("sectionTitle")
        hb = QPushButton("আরও")
        hb.clicked.connect(lambda: self.switch_view("duas"))
        hh.addWidget(ht, 1)
        hh.addWidget(hb)
        hl2.addLayout(hh)
        self._dash_hadith = QLabel("")
        self._dash_hadith.setObjectName("banglaSerif")
        self._dash_hadith.setWordWrap(True)
        self._dash_hadith.setStyleSheet("font-size:14px;line-height:1.7;")
        self._dash_hadith_ref = QLabel("")
        self._dash_hadith_ref.setObjectName("muted")
        hl2.addWidget(self._dash_hadith)
        hl2.addWidget(self._dash_hadith_ref)
        rcol.addWidget(hc)

        qc, ql = make_card("card", margins=18, spacing=8)
        qh = QLabel("কিবলা দিকনির্দেশনা")
        qh.setObjectName("sectionTitle")
        ql.addWidget(qh)
        qr = QHBoxLayout()
        self._dash_compass = QiblaCompassWidget(112)
        qr.addWidget(self._dash_compass)
        qmeta = QVBoxLayout()
        self._dash_qibla_deg = QLabel("—")
        self._dash_qibla_deg.setStyleSheet("font-size:22px;font-weight:700;color:#edd078;")
        self._dash_qibla_dir = QLabel("—")
        self._dash_qibla_dist = QLabel("—")
        self._dash_qibla_dist.setObjectName("muted")
        qmeta.addWidget(self._dash_qibla_deg)
        qmeta.addWidget(self._dash_qibla_dir)
        qmeta.addWidget(self._dash_qibla_dist)
        qmeta.addStretch(1)
        qr.addLayout(qmeta, 1)
        ql.addLayout(qr)
        rcol.addWidget(qc)
        rcol.addStretch(1)

        grid.addLayout(rcol, 2)
        lay.addLayout(grid)
        lay.addStretch(1)
        return w

    # ================= 2. Prayer Times View =================
    def _build_prayers_view(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(26, 22, 26, 26)
        lay.setSpacing(16)

        hdr = QHBoxLayout()
        tl = QVBoxLayout()
        t = QLabel("নামাজের সময়সূচি")
        t.setObjectName("pageTitle")
        self._pr_sub = QLabel("হানাফি মাযহাব • করাচি পদ্ধতি")
        self._pr_sub.setObjectName("pageSub")
        tl.addWidget(t)
        tl.addWidget(self._pr_sub)
        hdr.addLayout(tl, 1)
        for text, cb, is_gold in [
            ("‹ আগের দিন", lambda: self._fetch_prayer_async(self._prayer_offset - 1), False),
            ("আজ", lambda: self._fetch_prayer_async(0), True),
            ("পরের দিন ›", lambda: self._fetch_prayer_async(self._prayer_offset + 1), False),
            ("↻ আপডেট", lambda: self._fetch_prayer_async(self._prayer_offset, force_online=True), False),
        ]:
            b = QPushButton(text)
            if is_gold:
                b.setObjectName("goldBtn")
            b.clicked.connect(cb)
            hdr.addWidget(b)
        lay.addLayout(hdr)

        grid = QHBoxLayout()
        grid.setSpacing(16)

        left_c, left_l = make_card("card", margins=18, spacing=10)
        lh = QHBoxLayout()
        self._pr_date_title = QLabel("আজকের ওয়াক্তসমূহ")
        self._pr_date_title.setObjectName("sectionTitle")
        self._pr_hijri = QLabel("")
        self._pr_hijri.setObjectName("muted")
        lh.addWidget(self._pr_date_title, 1)
        lh.addWidget(self._pr_hijri)
        left_l.addLayout(lh)
        self._pr_list_lay = QVBoxLayout()
        self._pr_list_lay.setSpacing(8)
        left_l.addLayout(self._pr_list_lay)
        left_l.addStretch(1)
        grid.addWidget(left_c, 3)

        right_c, right_l = make_card("card", margins=18, spacing=10)
        rt = QLabel("কিবলা কম্পাস")
        rt.setObjectName("sectionTitle")
        rt.setAlignment(Qt.AlignmentFlag.AlignCenter)
        right_l.addWidget(rt)
        self._full_compass = QiblaCompassWidget(196)
        right_l.addWidget(self._full_compass, alignment=Qt.AlignmentFlag.AlignCenter)
        self._full_qibla_deg = QLabel("—")
        self._full_qibla_deg.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._full_qibla_deg.setStyleSheet("font-size:24px;font-weight:700;color:#edd078;")
        self._full_qibla_info = QLabel("—")
        self._full_qibla_info.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._full_qibla_info.setObjectName("muted")
        right_l.addWidget(self._full_qibla_deg)
        right_l.addWidget(self._full_qibla_info)
        ar = QHBoxLayout()
        bt1 = QPushButton("♪ আজান শুনুন")
        bt1.setObjectName("goldBtn")
        bt1.clicked.connect(lambda: self.audio.play_adhan("আজান (টেস্ট)"))
        bt2 = QPushButton("■ থামান")
        bt2.clicked.connect(self.audio.stop)
        ar.addWidget(bt1)
        ar.addWidget(bt2)
        right_l.addLayout(ar)
        right_l.addStretch(1)
        grid.addWidget(right_c, 2)
        lay.addLayout(grid)

        self._prohib_grid = QHBoxLayout()
        self._prohib_grid.setSpacing(12)
        lay.addLayout(self._prohib_grid)
        lay.addStretch(1)
        return w

    # ================= 3. Al-Quran View =================
    def _build_quran_view(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(26, 22, 26, 12)
        lay.setSpacing(12)

        hdr = QHBoxLayout()
        tl = QVBoxLayout()
        t = QLabel("আল-কুরআনুল কারীম")
        t.setObjectName("pageTitle")
        s = QLabel("সকল ১১৪টি সূরা • আরবি তেলাওয়াত, বাংলা অনুবাদ ও অডিও")
        s.setObjectName("pageSub")
        tl.addWidget(t)
        tl.addWidget(s)
        hdr.addLayout(tl, 1)
        last_btn = QPushButton("সর্বশেষ পঠিত")
        last_btn.setObjectName("goldBtn")
        last_btn.clicked.connect(lambda: self._open_surah(int(self.store.get_config().get("last_read", {}).get("surah", 1))))
        hdr.addWidget(last_btn)
        lay.addLayout(hdr)

        self._q_stack = QStackedWidget()
        lay.addWidget(self._q_stack, 1)

        # List pane
        lp = QWidget()
        ll = QVBoxLayout(lp)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(10)
        bar = QHBoxLayout()
        self._q_search = QLineEdit()
        self._q_search.setPlaceholderText("সূরার নাম বা নম্বর খুঁজুন...")
        self._q_search.textChanged.connect(self._render_surah_list)
        bar.addWidget(self._q_search, 1)
        self._q_filter_group = QButtonGroup(self)
        for val, text in [("all", "সব (১১৪)"), ("মক্কী", "মক্কী"), ("মাদানী", "মাদানী"), ("fav", "প্রিয়")]:
            c = QPushButton(text)
            c.setObjectName("chipBtn")
            c.setCheckable(True)
            c.clicked.connect(lambda _ch, v=val: self._set_q_filter(v))
            if val == "all":
                c.setChecked(True)
            self._q_filter_group.addButton(c)
            bar.addWidget(c)
        ll.addLayout(bar)
        self._surah_grid_host = QWidget()
        self._surah_grid = QGridLayout(self._surah_grid_host)
        self._surah_grid.setSpacing(10)
        ll.addWidget(wrap_scroll(self._surah_grid_host), 1)
        self._q_stack.addWidget(lp)

        # Reader pane
        rp = QWidget()
        rl = QVBoxLayout(rp)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(10)
        rh_card, rhl = make_card("card", margins=14, spacing=8)
        rtop = QHBoxLayout()
        back = QPushButton("‹ তালিকা")
        back.clicked.connect(lambda: self._q_stack.setCurrentIndex(0))
        self._qr_title = QLabel("—")
        self._qr_title.setStyleSheet("font-size:18px;font-weight:700;color:#edd078;")
        self._qr_reciter = QComboBox()
        for rec in RECITERS:
            self._qr_reciter.addItem(rec["name_bn"], rec["id"])
        self._qr_reciter.currentIndexChanged.connect(self._on_reader_pref_change)
        play_surah = QPushButton("▶ পূর্ণ সূরা")
        play_surah.setObjectName("goldBtn")
        play_surah.clicked.connect(self._play_current_surah)
        rtop.addWidget(back)
        rtop.addWidget(self._qr_title, 1)
        rtop.addWidget(self._qr_reciter)
        rtop.addWidget(play_surah)
        rhl.addLayout(rtop)
        rl.addWidget(rh_card)

        self._qr_host = QWidget()
        self._qr_lay = QVBoxLayout(self._qr_host)
        self._qr_lay.setSpacing(10)
        rl.addWidget(wrap_scroll(self._qr_host), 1)

        nav_row = QHBoxLayout()
        self._qr_prev = QPushButton("‹ পূর্ববর্তী সূরা")
        self._qr_prev.clicked.connect(lambda: self._open_surah((self._current_surah["meta"]["number"] - 1) if self._current_surah else 1))
        self._qr_next = QPushButton("পরবর্তী সূরা ›")
        self._qr_next.clicked.connect(lambda: self._open_surah((self._current_surah["meta"]["number"] + 1) if self._current_surah else 2))
        nav_row.addWidget(self._qr_prev)
        nav_row.addStretch(1)
        nav_row.addWidget(self._qr_next)
        rl.addLayout(nav_row)

        self._q_stack.addWidget(rp)
        return w

    def _set_q_filter(self, val: str) -> None:
        self._quran_filter = val
        self._render_surah_list()

    def _on_reader_pref_change(self) -> None:
        rec = self._qr_reciter.currentData()
        if rec:
            self.store.update_config({"quran_reciter": rec})

    # ================= 4. Duas & Hadith View =================
    def _build_duas_view(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(26, 22, 26, 12)
        lay.setSpacing(12)

        hdr = QHBoxLayout()
        tl = QVBoxLayout()
        t = QLabel("মাসনূন দোয়া ও সহীহ হাদীস")
        t.setObjectName("pageTitle")
        s = QLabel("প্রামাণ্য দৈনন্দিন দোয়া এবং নির্বাচিত বাংলা সহীহ হাদীস")
        s.setObjectName("pageSub")
        tl.addWidget(t)
        tl.addWidget(s)
        hdr.addLayout(tl, 1)
        self._cm_group = QButtonGroup(self)
        for mode, text in [("dua", "মাসনূন দোয়া (২৪)"), ("hadith", "সহীহ হাদীস (২০)")]:
            b = QPushButton(text)
            b.setObjectName("chipBtn")
            b.setCheckable(True)
            if mode == "dua":
                b.setChecked(True)
            b.clicked.connect(lambda _c, m=mode: self._set_content_mode(m))
            self._cm_group.addButton(b)
            hdr.addWidget(b)
        lay.addLayout(hdr)

        self._c_search = QLineEdit()
        self._c_search.setPlaceholderText("দোয়া বা হাদীস খুঁজুন...")
        self._c_search.textChanged.connect(self._render_content_cards)
        lay.addWidget(self._c_search)

        self._c_cat_bar = QHBoxLayout()
        self._c_cat_bar.setSpacing(6)
        lay.addLayout(self._c_cat_bar)

        self._c_host = QWidget()
        self._c_lay = QVBoxLayout(self._c_host)
        self._c_lay.setSpacing(12)
        lay.addWidget(wrap_scroll(self._c_host), 1)
        return w

    def _set_content_mode(self, mode: str) -> None:
        self._content_mode = mode
        self._content_cat = "সব"
        self._render_content_cards()

    # ================= 5. Digital Tasbih View =================
    def _build_tasbih_view(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(26, 22, 26, 26)
        lay.setSpacing(16)

        hdr = QHBoxLayout()
        tl = QVBoxLayout()
        t = QLabel("ডিজিটাল তাসবীহ")
        t.setObjectName("pageTitle")
        s = QLabel("গণনা করতে ডায়ালে ক্লিক করুন অথবা Space বাটন চাপুন")
        s.setObjectName("pageSub")
        tl.addWidget(t)
        tl.addWidget(s)
        hdr.addLayout(tl, 1)
        self._ts_grand = QLabel("সর্বমোট: ০")
        self._ts_grand.setStyleSheet("padding:6px 13px;border-radius:12px;background:#101319;border:1px solid rgba(212,175,55,0.28);color:#edd078;")
        hdr.addWidget(self._ts_grand)
        lay.addLayout(hdr)

        grid = QHBoxLayout()
        grid.setSpacing(18)

        stage, sl = make_card("card", margins=24, spacing=10)
        self._ts_ar = QLabel("سُبْحَانَ اللَّهِ")
        self._ts_ar.setObjectName("arabicText")
        self._ts_ar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._ts_ar.setStyleSheet("font-size:28px;color:#edd078;")
        self._ts_bn = QLabel("সুবহানাল্লাহ")
        self._ts_bn.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._ts_bn.setStyleSheet("font-size:17px;font-weight:700;")
        self._ts_dial = TasbihDialWidget()
        self._ts_dial.clicked.connect(self._increment_tasbih)
        sl.addWidget(self._ts_ar)
        sl.addWidget(self._ts_bn)
        sl.addWidget(self._ts_dial, alignment=Qt.AlignmentFlag.AlignCenter)

        trow = QHBoxLayout()
        trow.setAlignment(Qt.AlignmentFlag.AlignCenter)
        for tgt, lbl in [(33, "৩৩"), (34, "৩৪"), (99, "৯৯"), (100, "১০০"), (0, "অসীম")]:
            b = QPushButton(lbl)
            b.setObjectName("chipBtn")
            b.clicked.connect(lambda _c, tg=tgt: self._set_tasbih_target(tg))
            trow.addWidget(b)
        sl.addLayout(trow)

        act = QHBoxLayout()
        act.setAlignment(Qt.AlignmentFlag.AlignCenter)
        br = QPushButton("↺ শূন্য করুন")
        br.clicked.connect(self._reset_tasbih)
        self._ts_sound_btn = QPushButton("🔊 শব্দ: চালু")
        self._ts_sound_btn.clicked.connect(self._toggle_tasbih_sound)
        self._ts_item_total = QLabel("মোট: ০")
        self._ts_item_total.setObjectName("gold")
        act.addWidget(br)
        act.addWidget(self._ts_sound_btn)
        act.addSpacing(8)
        act.addWidget(self._ts_item_total)
        sl.addLayout(act)
        grid.addWidget(stage, 3)

        rc, rl = make_card("card", margins=18, spacing=10)
        rh = QLabel("জিকির তালিকা")
        rh.setObjectName("sectionTitle")
        rl.addWidget(rh)
        self._ts_list_lay = QVBoxLayout()
        self._ts_list_lay.setSpacing(7)
        rl.addLayout(self._ts_list_lay)
        rl.addSpacing(8)
        add_lbl = QLabel("নতুন জিকির যোগ করুন")
        add_lbl.setObjectName("muted")
        rl.addWidget(add_lbl)
        self._ts_new_bn = QLineEdit()
        self._ts_new_bn.setPlaceholderText("বাংলা নাম")
        self._ts_new_ar = QLineEdit()
        self._ts_new_ar.setPlaceholderText("আরবি (ঐচ্ছিক)")
        self._ts_new_ar.setAlignment(Qt.AlignmentFlag.AlignRight)
        arow = QHBoxLayout()
        self._ts_new_tgt = QSpinBox()
        self._ts_new_tgt.setRange(0, 10000)
        self._ts_new_tgt.setValue(33)
        b_add = QPushButton("+ যোগ")
        b_add.setObjectName("goldBtn")
        b_add.clicked.connect(self._add_custom_dhikr)
        arow.addWidget(self._ts_new_tgt)
        arow.addWidget(b_add, 1)
        rl.addWidget(self._ts_new_bn)
        rl.addWidget(self._ts_new_ar)
        rl.addLayout(arow)
        rl.addStretch(1)
        grid.addWidget(rc, 2)

        lay.addLayout(grid)
        lay.addStretch(1)
        return w

    # ================= 6. Prayer Tracker View =================
    def _build_tracker_view(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(26, 22, 26, 26)
        lay.setSpacing(16)

        hdr = QHBoxLayout()
        tl = QVBoxLayout()
        t = QLabel("দৈনিক নামাজ ট্র্যাকার")
        t.setObjectName("pageTitle")
        s = QLabel("৫ ওয়াক্ত নামাজের ধারাবাহিকতা ও পরিসংখ্যান")
        s.setObjectName("pageSub")
        tl.addWidget(t)
        tl.addWidget(s)
        hdr.addLayout(tl, 1)
        bp = QPushButton("‹ আগের দিন")
        bp.clicked.connect(lambda: self._shift_tracker_day(-1))
        self._tr_date_lbl = QLabel("আজ")
        self._tr_date_lbl.setStyleSheet("padding:6px 14px;border-radius:10px;background:#101319;border:1px solid rgba(212,175,55,0.28);")
        bn = QPushButton("পরের দিন ›")
        bn.clicked.connect(lambda: self._shift_tracker_day(1))
        hdr.addWidget(bp)
        hdr.addWidget(self._tr_date_lbl)
        hdr.addWidget(bn)
        lay.addLayout(hdr)

        stats = QGridLayout()
        stats.setSpacing(12)
        self._tr_tiles: Dict[str, QLabel] = {}
        for i, (k, lbl) in enumerate([
            ("streak", "টানা ৫ ওয়াক্ত (Streak)"),
            ("week", "গত ৭ দিন"),
            ("jamaah", "জামাতে (৩০ দিন)"),
            ("qaza", "কাযা (৩০ দিন)"),
        ]):
            f, fl = make_card("statTile", margins=14, spacing=3)
            l1 = QLabel(lbl)
            l1.setObjectName("muted")
            l2 = QLabel("—")
            l2.setObjectName("tileValue")
            fl.addWidget(l1)
            fl.addWidget(l2)
            stats.addWidget(f, 0, i)
            self._tr_tiles[k] = l2
        lay.addLayout(stats)

        grid = QHBoxLayout()
        grid.setSpacing(16)
        lc, ll = make_card("card", margins=18, spacing=10)
        lt = QLabel("নামাজের অবস্থা")
        lt.setObjectName("sectionTitle")
        ll.addWidget(lt)
        self._tr_rows_lay = QVBoxLayout()
        self._tr_rows_lay.setSpacing(9)
        ll.addLayout(self._tr_rows_lay)
        ll.addStretch(1)
        grid.addWidget(lc, 3)

        rc = QVBoxLayout()
        rc.setSpacing(14)
        wc, wl = make_card("card", margins=16, spacing=8)
        wt = QLabel("সাপ্তাহিক অগ্রগতি")
        wt.setObjectName("sectionTitle")
        wl.addWidget(wt)
        self._weekly_bars = WeeklyBarsWidget()
        wl.addWidget(self._weekly_bars)
        rc.addWidget(wc)

        mc, ml = make_card("card", margins=16, spacing=8)
        mt = QLabel("গত ৩০ দিনের চিত্র")
        mt.setObjectName("sectionTitle")
        ml.addWidget(mt)
        self._heatmap = HeatmapWidget()
        ml.addWidget(self._heatmap)
        rc.addWidget(mc)
        rc.addStretch(1)
        grid.addLayout(rc, 2)

        lay.addLayout(grid)
        lay.addStretch(1)
        return w

    # ================= 7. Settings View =================
    def _build_settings_view(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(26, 22, 26, 26)
        lay.setSpacing(16)

        t = QLabel("সেটিংস ও পছন্দসমূহ")
        t.setObjectName("pageTitle")
        s = QLabel("জেলা, আজান, সিস্টেম ট্রে, Auto-Start এবং কুরআন কনফিগারেশন")
        s.setObjectName("pageSub")
        lay.addWidget(t)
        lay.addWidget(s)

        grid = QGridLayout()
        grid.setSpacing(16)

        # Location card
        c1, l1 = make_card("card", margins=18, spacing=10)
        l1.addWidget(self._sec_lbl("অবস্থান ও হিসাব পদ্ধতি"))
        self._set_district = QComboBox()
        for d in get_all_districts():
            self._set_district.addItem(f"{d['bn']} — {d['division']} ({d['en']})", d["id"])
        self._set_district.currentIndexChanged.connect(self._on_district_changed)
        l1.addWidget(QLabel("জেলা নির্বাচন (৬৪ জেলা, ডিফল্ট: ফেনী)"))
        l1.addWidget(self._set_district)

        self._set_school = QComboBox()
        self._set_school.addItem("হানাফি (বাংলাদেশ স্ট্যান্ডার্ড)", 1)
        self._set_school.addItem("শাফি / হাম্বলী / মালিকী", 0)
        self._set_school.currentIndexChanged.connect(self._on_school_changed)
        l1.addWidget(QLabel("মাযহাব (আসরের সময়)"))
        l1.addWidget(self._set_school)

        self._set_hijri_off = QSpinBox()
        self._set_hijri_off.setRange(-2, 2)
        self._set_hijri_off.valueChanged.connect(lambda v: self._save_and_refresh_prayer({"hijri_offset": v}))
        l1.addWidget(QLabel("হিজরি তারিখ সমন্বয় (দিন)"))
        l1.addWidget(self._set_hijri_off)
        l1.addStretch(1)
        grid.addWidget(c1, 0, 0)

        # Adhan & notifications card
        c2, l2 = make_card("card", margins=18, spacing=10)
        l2.addWidget(self._sec_lbl("আজান ও নোটিফিকেশন (pygame / plyer)"))
        self._set_notify = QCheckBox("ডেস্কটপ নোটিফিকেশন চালু রাখুন")
        self._set_notify.toggled.connect(lambda ch: self.store.update_config({"notifications_enabled": ch}))
        self._set_adhan = QCheckBox("ওয়াক্তে আজান বাজান")
        self._set_adhan.toggled.connect(lambda ch: self.store.update_config({"adhan_enabled": ch}))
        self._set_pre = QSpinBox()
        self._set_pre.setRange(0, 60)
        self._set_pre.valueChanged.connect(lambda v: self.store.update_config({"pre_reminder_minutes": v}))
        self._set_vol = QSlider(Qt.Orientation.Horizontal)
        self._set_vol.setRange(0, 100)
        self._set_vol.valueChanged.connect(lambda v: self.audio.set_volume(v / 100.0))
        self._set_adhan_lbl = QLabel("—")
        self._set_adhan_lbl.setObjectName("muted")
        l2.addWidget(self._set_notify)
        l2.addWidget(self._set_adhan)
        l2.addWidget(QLabel("পূর্ব-সতর্কতা (মিনিট আগে, ০ = বন্ধ)"))
        l2.addWidget(self._set_pre)
        l2.addWidget(QLabel("ভলিউম"))
        l2.addWidget(self._set_vol)
        l2.addWidget(self._set_adhan_lbl)
        brow = QHBoxLayout()
        bd = QPushButton("↓ আজান ডাউনলোড")
        bd.setObjectName("goldBtn")
        bd.clicked.connect(lambda: self.audio.download_adhan_async(lambda ok, m: self.sig_adhan_downloaded.emit(ok, m)))
        bc = QPushButton("কাস্টম MP3")
        bc.clicked.connect(self._choose_custom_adhan)
        bt = QPushButton("♪ টেস্ট")
        bt.clicked.connect(lambda: self.audio.play_adhan("আজান (টেস্ট)"))
        brow.addWidget(bd)
        brow.addWidget(bc)
        brow.addWidget(bt)
        l2.addLayout(brow)
        l2.addStretch(1)
        grid.addWidget(c2, 0, 1)

        # System Tray & Autostart card
        c3, l3 = make_card("card", margins=18, spacing=10)
        l3.addWidget(self._sec_lbl("সিস্টেম ট্রে ও Auto-Start"))
        self._set_autostart = QCheckBox("কম্পিউটার চালু হলেই স্বয়ংক্রিয়ভাবে চালু (Auto-Start)")
        self._set_autostart.toggled.connect(lambda ch: self.store.update_config({"autostart": ch}))
        self._set_min_tray = QCheckBox("উইন্ডো বন্ধ করলে সিস্টেম ট্রে-তে লুকিয়ে রাখুন")
        self._set_min_tray.toggled.connect(lambda ch: self.store.update_config({"minimize_to_tray": ch}))
        l3.addWidget(self._set_autostart)
        l3.addWidget(self._set_min_tray)
        l3.addWidget(QLabel("সিস্টেম ট্রে (pystray)-এ পরবর্তী নামাজ ও লাইভ কাউন্টডাউন প্রদর্শিত হয়।"))
        l3.addStretch(1)
        grid.addWidget(c3, 1, 0)

        # Quran & Cache card
        c4, l4 = make_card("card", margins=18, spacing=10)
        l4.addWidget(self._sec_lbl("কুরআন ও অফলাইন ক্যাশ"))
        self._set_trans = QComboBox()
        for tr in TRANSLATIONS:
            self._set_trans.addItem(tr["name_bn"], tr["id"])
        self._set_trans.currentIndexChanged.connect(lambda: self.store.update_config({"quran_translation": self._set_trans.currentData()}))
        self._set_ar_size = QSpinBox()
        self._set_ar_size.setRange(18, 42)
        self._set_ar_size.valueChanged.connect(lambda v: self.store.update_config({"arabic_font_size": v}))
        self._set_cache_lbl = QLabel("—")
        self._set_cache_lbl.setObjectName("muted")
        b_clear = QPushButton("ক্যাশ মুছুন")
        b_clear.setObjectName("dangerBtn")
        b_clear.clicked.connect(self._clear_cache)
        l4.addWidget(QLabel("বাংলা অনুবাদক"))
        l4.addWidget(self._set_trans)
        l4.addWidget(QLabel("আরবি ফন্ট সাইজ"))
        l4.addWidget(self._set_ar_size)
        l4.addWidget(self._set_cache_lbl)
        l4.addWidget(b_clear)
        l4.addStretch(1)
        grid.addWidget(c4, 1, 1)

        lay.addLayout(grid)
        lay.addStretch(1)
        return w

    def _sec_lbl(self, txt: str) -> QLabel:
        l = QLabel(txt)
        l.setObjectName("sectionTitle")
        return l

    # ================= Rendering & State Sync =================
    def _render_all_initial(self) -> None:
        self._render_dashboard()
        self._render_prayers_view()
        self._render_surah_list()
        self._render_content_cards()
        self._render_tasbih()
        self._render_tracker()
        self._refresh_settings_ui()

    def _render_dashboard(self) -> None:
        p = self._today_payload
        self._dash_date_line.setText(f"{p['date_bn']}  •  {p['hijri_bn']}")
        self._dash_dist_btn.setText(f"📍 {p['district']['bn']}")
        self._dash_src_lbl.setText(p["source_bn"])

        sp = p["special"]
        self._dash_tiles["sehri"][0].setText(sp["sehri_bn"])
        self._dash_tiles["iftar"][0].setText(sp["iftar_bn"])
        self._dash_tiles["sunrise"][0].setText(sp["sunrise_bn"])
        self._dash_tiles["sunrise"][1].setText(f"ইশরাক: {sp['ishraq_bn']}")
        self._dash_tiles["tahajjud"][0].setText(sp["tahajjud_bn"])
        self._dash_tiles["tahajjud"][1].setText(f"মধ্যরাত: {sp['midnight_bn']}")

        self._dash_compass.set_bearing(p["qibla"]["bearing"])
        self._dash_qibla_deg.setText(p["qibla"]["bearing_bn"])
        self._dash_qibla_dir.setText(p["qibla"]["direction_bn"])
        self._dash_qibla_dist.setText(f"মক্কা থেকে দূরত্ব: {p['qibla']['distance_km_bn']} কি.মি.")

        # Daily Hadith
        doy = dt.date.today().timetuple().tm_yday
        h = HADITHS[doy % len(HADITHS)]
        self._dash_hadith.setText(f"“{h['text_bn']}”")
        self._dash_hadith_ref.setText(f"{h['narrator_bn']} • {h['reference_bn']}")

        # 5 prayers list with quick track buttons
        today_st = self.store.get_tracker_summary().get("today", {})
        clear_layout(self._dash_prayers_lay)
        for pr in p["prayers"]:
            is_next = p["live"]["next_id"] == pr["id"]
            row, rl = make_card("prayerRowNext" if is_next else "prayerRow", margins=11, spacing=0)
            hb = QHBoxLayout()
            rl.addLayout(hb)
            left = QVBoxLayout()
            nm = QLabel(pr["name_bn"])
            nm.setStyleSheet(f"font-size:15px;font-weight:700;color:{'#edd078' if is_next else '#f4f0e6'};")
            rk = QLabel(pr["rakat"])
            rk.setObjectName("muted")
            left.addWidget(nm)
            left.addWidget(rk)
            ar = QLabel(pr["name_ar"])
            ar.setObjectName("arabicText")
            ar.setStyleSheet("font-size:17px;color:#9c978c;")
            tm = QVBoxLayout()
            t1 = QLabel(pr["start_bn"])
            t1.setStyleSheet("font-size:14px;font-weight:700;")
            t2 = QLabel(f"শেষ: {pr['end_bn']}")
            t2.setObjectName("muted")
            tm.addWidget(t1)
            tm.addWidget(t2)
            st = today_st.get(pr["id"], "pending")
            chk = QPushButton("★" if st == "jamaah" else "✓" if st == "done" else "○")
            chk.setFixedSize(36, 36)
            if st == "done":
                chk.setObjectName("statusDone")
            elif st == "jamaah":
                chk.setObjectName("statusJamaah")
            chk.clicked.connect(lambda _c, pid=pr["id"], cur=st: self._quick_track(pid, cur))
            hb.addLayout(left, 2)
            hb.addWidget(ar, 1)
            hb.addLayout(tm, 2)
            hb.addWidget(chk)
            self._dash_prayers_lay.addWidget(row)

    def _quick_track(self, pid: str, cur: str) -> None:
        nxt = "done" if cur == "pending" else "jamaah" if cur == "done" else "pending"
        self.store.set_tracker_status(dt.date.today().isoformat(), pid, nxt)
        self._render_dashboard()

    def _render_prayers_view(self) -> None:
        p = self._viewed_payload
        self._pr_sub.setText(f"{p['district']['bn']} • {'হানাফি' if p['school']==1 else 'শাফি'} • {p['source_bn']}")
        self._pr_date_title.setText(p["date_bn"])
        self._pr_hijri.setText(p["hijri_bn"])
        self._full_compass.set_bearing(p["qibla"]["bearing"])
        self._full_qibla_deg.setText(p["qibla"]["bearing_bn"])
        self._full_qibla_info.setText(f"{p['qibla']['direction_bn']} • {p['qibla']['distance_km_bn']} কি.মি.")

        alerts = self.store.get_config().get("prayer_alerts", {})
        clear_layout(self._pr_list_lay)
        for pr in p["prayers"]:
            is_next = self._prayer_offset == 0 and p["live"]["next_id"] == pr["id"]
            row, rl = make_card("prayerRowNext" if is_next else "prayerRow", margins=12, spacing=0)
            hb = QHBoxLayout()
            rl.addLayout(hb)
            nm = QLabel(f"{pr['name_bn']}  ({pr['name_ar']})")
            nm.setStyleSheet(f"font-size:15px;font-weight:700;color:{'#edd078' if is_next else '#f4f0e6'};")
            tm = QLabel(f"{pr['start_bn']} — {pr['end_bn']}")
            tm.setStyleSheet("font-size:14px;font-weight:600;")
            on = alerts.get(pr["id"], {}).get("adhan", True)
            tb = QPushButton("🔔 চালু" if on else "🔕 বন্ধ")
            if on:
                tb.setObjectName("goldBtn")
            tb.clicked.connect(lambda _c, pid=pr["id"], cur=on: self._toggle_prayer_adhan(pid, cur))
            hb.addWidget(nm, 2)
            hb.addWidget(tm, 2)
            hb.addWidget(tb)
            self._pr_list_lay.addWidget(row)

        clear_layout(self._prohib_grid)
        for ph in p["prohibited"]:
            cf, cl = make_card("prohibitedCard", margins=14, spacing=4)
            t = QLabel(f"⛔ {ph['title_bn']}")
            t.setStyleSheet("color:#f29d9d;font-weight:700;")
            rng = QLabel(f"{ph['start_bn']} — {ph['end_bn']}")
            rng.setStyleSheet("font-size:15px;font-weight:700;")
            ds = QLabel(ph["desc_bn"])
            ds.setObjectName("muted")
            ds.setWordWrap(True)
            cl.addWidget(t)
            cl.addWidget(rng)
            cl.addWidget(ds)
            self._prohib_grid.addWidget(cf)

    def _toggle_prayer_adhan(self, pid: str, cur: bool) -> None:
        self.store.update_config({"prayer_alerts": {pid: {"adhan": not cur}}})
        self._render_prayers_view()

    def _render_surah_list(self) -> None:
        clear_layout(self._surah_grid)
        q = self._q_search.text().strip().lower()
        favs = set(self.store.get_favorites().get("surah", []))
        items = [
            s for s in self.quran.list_surahs()
            if (self._quran_filter == "all"
                or (self._quran_filter == "fav" and str(s["number"]) in favs)
                or s["type_bn"] == self._quran_filter)
            and (not q or q in str(s["number"]) or q in to_bn(s["number"]) or q in s["name_bn"].lower() or q in s["name_en"].lower() or q in s["name_ar"])
        ]
        cols = 3
        for idx, s in enumerate(items):
            f, fl = make_card("prayerRow", margins=12, spacing=0)
            f.setCursor(Qt.CursorShape.PointingHandCursor)
            hb = QHBoxLayout()
            fl.addLayout(hb)
            badge = QLabel(to_bn(s["number"]))
            badge.setFixedSize(36, 36)
            badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
            badge.setStyleSheet("background:rgba(212,175,55,0.14);border:1px solid rgba(212,175,55,0.38);border-radius:9px;color:#edd078;font-weight:700;")
            mid = QVBoxLayout()
            mid.setSpacing(1)
            n1 = QLabel(f"{s['name_bn']} {'★' if str(s['number']) in favs else ''}")
            n1.setStyleSheet("font-weight:700;font-size:14px;")
            n2 = QLabel(f"{s['meaning_bn']} • {to_bn(s['ayahs'])} আয়াত")
            n2.setObjectName("muted")
            mid.addWidget(n1)
            mid.addWidget(n2)
            ar = QLabel(s["name_ar"])
            ar.setObjectName("arabicText")
            ar.setStyleSheet("font-size:19px;color:#d4af37;")
            hb.addWidget(badge)
            hb.addLayout(mid, 1)
            hb.addWidget(ar)
            f.mousePressEvent = lambda _e, num=s["number"]: self._open_surah(num)
            self._surah_grid.addWidget(f, idx // cols, idx % cols)

    def _open_surah(self, number: int) -> None:
        num = max(1, min(114, number))
        self._q_stack.setCurrentIndex(1)
        cfg = self.store.get_config()
        idx = self._qr_reciter.findData(cfg.get("quran_reciter", "ar.alafasy"))
        if idx >= 0:
            self._qr_reciter.blockSignals(True)
            self._qr_reciter.setCurrentIndex(idx)
            self._qr_reciter.blockSignals(False)
        self._qr_title.setText("লোড হচ্ছে...")
        clear_layout(self._qr_lay)
        lbl = QLabel("সূরা লোড হচ্ছে, অনুগ্রহ করে অপেক্ষা করুন...")
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl.setObjectName("muted")
        self._qr_lay.addWidget(lbl)

        def worker() -> None:
            data = self.quran.get_surah(num, translation=cfg.get("quran_translation"), reciter=cfg.get("quran_reciter"))
            self.sig_surah_loaded.emit(data)

        threading.Thread(target=worker, daemon=True).start()

    def _render_surah_reader(self, data: Dict[str, Any]) -> None:
        self._current_surah = data
        meta = data["meta"]
        self._qr_title.setText(f"{to_bn(meta['number'])}. {meta['name_bn']}  ({meta['name_ar']})")
        self._qr_prev.setEnabled(meta["number"] > 1)
        self._qr_next.setEnabled(meta["number"] < 114)
        self.store.update_config({"last_read": {"surah": meta["number"], "ayah": 1, "name_bn": meta["name_bn"]}})

        clear_layout(self._qr_lay)
        ar_sz = int(self.store.get_config().get("arabic_font_size", 24))
        if not data.get("ayahs"):
            el = QLabel(data.get("error_bn", "আয়াত পাওয়া যায়নি।"))
            el.setWordWrap(True)
            el.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._qr_lay.addWidget(el)
            return

        if meta["number"] not in (1, 9):
            bis = QLabel("بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ")
            bis.setObjectName("arabicText")
            bis.setAlignment(Qt.AlignmentFlag.AlignCenter)
            bis.setStyleSheet(f"font-size:{ar_sz + 4}px;color:#edd078;padding:12px;")
            self._qr_lay.addWidget(bis)

        for a in data["ayahs"]:
            card, cl = make_card("card", margins=16, spacing=10)
            top = QHBoxLayout()
            badge = QLabel(f"আয়াত {to_bn(a['numberInSurah'])}")
            badge.setStyleSheet("color:#edd078;font-weight:700;")
            bp = QPushButton("▶ শুনুন")
            bp.clicked.connect(lambda _c, ay=a: self.audio.play_quran_url(ay["audio_url"], f"{meta['name_bn']} — আয়াত {to_bn(ay['numberInSurah'])}", self._qr_reciter.currentText()))
            bc = QPushButton("কপি")
            bc.clicked.connect(lambda _c, ay=a: QApplication.clipboard().setText(f"{ay['ar']}\n{ay['bn']}\n— {meta['name_bn']}, আয়াত {to_bn(ay['numberInSurah'])}"))
            top.addWidget(badge, 1)
            top.addWidget(bp)
            top.addWidget(bc)
            ar_lbl = QLabel(a["ar"])
            ar_lbl.setObjectName("arabicText")
            ar_lbl.setWordWrap(True)
            ar_lbl.setAlignment(Qt.AlignmentFlag.AlignRight)
            ar_lbl.setStyleSheet(f"font-size:{ar_sz}px;line-height:1.9;")
            bn_lbl = QLabel(a["bn"])
            bn_lbl.setObjectName("banglaSerif")
            bn_lbl.setWordWrap(True)
            bn_lbl.setStyleSheet("font-size:14.5px;color:#ddd8cc;padding-top:6px;border-top:1px solid rgba(255,255,255,0.06);")
            cl.addLayout(top)
            cl.addWidget(ar_lbl)
            cl.addWidget(bn_lbl)
            self._qr_lay.addWidget(card)
        self._qr_lay.addStretch(1)

    def _play_current_surah(self) -> None:
        if not self._current_surah:
            return
        m = self._current_surah["meta"]
        self.audio.play_quran_url(self._current_surah["audio_url"], f"সূরা {m['name_bn']}", self._qr_reciter.currentText())

    def _render_content_cards(self) -> None:
        is_dua = self._content_mode == "dua"
        items = DUAS if is_dua else HADITHS
        favs = set(self.store.get_favorites().get(self._content_mode, []))
        cats = ["সব", "প্রিয়"] + list(dict.fromkeys(x["category"] for x in items))

        clear_layout(self._c_cat_bar)
        for c in cats:
            b = QPushButton(c)
            b.setObjectName("chipBtn")
            b.setCheckable(True)
            b.setChecked(self._content_cat == c)
            b.clicked.connect(lambda _ch, cat=c: self._set_content_cat(cat))
            self._c_cat_bar.addWidget(b)
        self._c_cat_bar.addStretch(1)

        q = self._c_search.text().strip().lower()
        clear_layout(self._c_lay)
        for item in items:
            if self._content_cat == "প্রিয়" and item["id"] not in favs:
                continue
            if self._content_cat not in ("সব", "প্রিয়") and item["category"] != self._content_cat:
                continue
            if q and q not in str(item).lower():
                continue
            card, cl = make_card("card", margins=18, spacing=8)
            hd = QHBoxLayout()
            title = QLabel(item["title_bn"] if is_dua else item["narrator_bn"])
            title.setStyleSheet("font-size:15px;font-weight:700;color:#edd078;")
            fb = QPushButton("★" if item["id"] in favs else "☆")
            if item["id"] in favs:
                fb.setObjectName("goldBtn")
            fb.setFixedWidth(40)
            fb.clicked.connect(lambda _c, iid=item["id"]: self._toggle_content_fav(iid))
            hd.addWidget(title, 1)
            hd.addWidget(fb)
            cl.addLayout(hd)
            if is_dua:
                ar = QLabel(item["arabic"])
                ar.setObjectName("arabicText")
                ar.setWordWrap(True)
                ar.setAlignment(Qt.AlignmentFlag.AlignRight)
                ar.setStyleSheet("font-size:21px;padding:8px;background:rgba(255,255,255,0.03);border-radius:9px;")
                pr = QLabel(f"উচ্চারণ: {item['pronunciation_bn']}")
                pr.setWordWrap(True)
                pr.setStyleSheet("color:#edd078;font-size:13px;")
                mn = QLabel(f"অর্থ: {item['meaning_bn']}")
                mn.setObjectName("banglaSerif")
                mn.setWordWrap(True)
                cl.addWidget(ar)
                cl.addWidget(pr)
                cl.addWidget(mn)
            else:
                tx = QLabel(f"“{item['text_bn']}”")
                tx.setObjectName("banglaSerif")
                tx.setWordWrap(True)
                tx.setStyleSheet("font-size:15px;")
                cl.addWidget(tx)
            ft = QHBoxLayout()
            ref = QLabel(f"{item['category']}  •  {item['reference_bn']}")
            ref.setObjectName("muted")
            cb = QPushButton("কপি")
            copy_str = f"{item['title_bn']}\n{item['arabic']}\n{item['meaning_bn']} ({item['reference_bn']})" if is_dua else f"“{item['text_bn']}” — {item['narrator_bn']} ({item['reference_bn']})"
            cb.clicked.connect(lambda _c, s=copy_str: QApplication.clipboard().setText(s))
            ft.addWidget(ref, 1)
            ft.addWidget(cb)
            cl.addLayout(ft)
            self._c_lay.addWidget(card)
        self._c_lay.addStretch(1)

    def _set_content_cat(self, cat: str) -> None:
        self._content_cat = cat
        self._render_content_cards()

    def _toggle_content_fav(self, item_id: str) -> None:
        self.store.toggle_favorite(self._content_mode, item_id)
        self._render_content_cards()

    # ================= Tasbih =================
    def _get_active_tasbih(self) -> Dict[str, Any]:
        items = self.store.get_tasbih_items()
        for t in items:
            if t["id"] == self._active_tasbih_id:
                return t
        self._active_tasbih_id = items[0]["id"]
        return items[0]

    def _render_tasbih(self) -> None:
        items = self.store.get_tasbih_items()
        cur = self._get_active_tasbih()
        self._ts_ar.setText(cur.get("arabic") or "سُبْحَانَ اللَّهِ")
        self._ts_bn.setText(cur["label_bn"])
        self._ts_dial.set_values(cur["count"], cur["target"])
        self._ts_item_total.setText(f"মোট: {to_bn(cur['total'])}")
        self._ts_grand.setText(f"সর্বমোট: {to_bn(sum(x['total'] for x in items))}")
        snd = self.store.get_config().get("tasbih_sound", True)
        self._ts_sound_btn.setText("🔊 শব্দ: চালু" if snd else "🔇 শব্দ: বন্ধ")

        clear_layout(self._ts_list_lay)
        for t in items:
            active = t["id"] == cur["id"]
            f, fl = make_card("prayerRowNext" if active else "prayerRow", margins=10, spacing=0)
            f.setCursor(Qt.CursorShape.PointingHandCursor)
            hb = QHBoxLayout()
            fl.addLayout(hb)
            nm = QLabel(t["label_bn"])
            nm.setStyleSheet(f"font-weight:700;color:{'#edd078' if active else '#f4f0e6'};")
            ct = QLabel(f"{to_bn(t['count'])} / {to_bn(t['target']) if t['target'] else '∞'}")
            ct.setObjectName("gold")
            hb.addWidget(nm, 1)
            hb.addWidget(ct)
            if t.get("is_custom"):
                dl = QPushButton("×")
                dl.setObjectName("dangerBtn")
                dl.setFixedWidth(30)
                dl.clicked.connect(lambda _c, tid=t["id"]: (self.store.delete_tasbih_item(tid), self._render_tasbih()))
                hb.addWidget(dl)
            f.mousePressEvent = lambda _e, tid=t["id"]: self._select_tasbih(tid)
            self._ts_list_lay.addWidget(f)

    def _select_tasbih(self, tid: str) -> None:
        self._active_tasbih_id = tid
        self._render_tasbih()

    def _increment_tasbih(self) -> None:
        cur = self._get_active_tasbih()
        self.audio.play_click()
        self.store.update_tasbih(cur["id"], cur["count"] + 1, cur["total"] + 1, cur["target"])
        self._render_tasbih()

    def _on_space_pressed(self) -> None:
        if self._current_view == "tasbih" and not isinstance(self.focusWidget(), QLineEdit):
            self._ts_dial.trigger_pulse()
            self._increment_tasbih()

    def _set_tasbih_target(self, target: int) -> None:
        cur = self._get_active_tasbih()
        self.store.update_tasbih(cur["id"], cur["count"], cur["total"], target)
        self._render_tasbih()

    def _reset_tasbih(self) -> None:
        cur = self._get_active_tasbih()
        self.store.update_tasbih(cur["id"], 0, cur["total"], cur["target"])
        self._render_tasbih()

    def _toggle_tasbih_sound(self) -> None:
        snd = self.store.get_config().get("tasbih_sound", True)
        self.store.update_config({"tasbih_sound": not snd})
        self._render_tasbih()

    def _add_custom_dhikr(self) -> None:
        bn = self._ts_new_bn.text().strip()
        if not bn:
            return
        self.store.add_tasbih_item(bn, self._ts_new_ar.text().strip(), self._ts_new_tgt.value())
        self._ts_new_bn.clear()
        self._ts_new_ar.clear()
        self._render_tasbih()

    # ================= Tracker =================
    def _shift_tracker_day(self, delta: int) -> None:
        nxt = self._tracker_date + dt.timedelta(days=delta)
        if nxt <= dt.date.today():
            self._tracker_date = nxt
            self._render_tracker()

    def _render_tracker(self) -> None:
        s = self.store.get_tracker_summary()
        ds = self._tracker_date.isoformat()
        self._tr_date_lbl.setText("আজ" if self._tracker_date == dt.date.today() else to_bn(ds))
        self._tr_tiles["streak"].setText(f"{to_bn(s['streak'])} দিন")
        self._tr_tiles["week"].setText(f"{to_bn(round(s['week_completed'] / s['week_total'] * 100))}%")
        self._tr_tiles["jamaah"].setText(to_bn(s["jamaah_count"]))
        self._tr_tiles["qaza"].setText(to_bn(s["qaza_count"]))

        day_map = s["month_map"].get(ds, {})
        clear_layout(self._tr_rows_lay)
        for pid in OBLIGATORY_PRAYERS:
            row, rl = make_card("prayerRow", margins=12, spacing=0)
            hb = QHBoxLayout()
            rl.addLayout(hb)
            nm = QLabel(PRAYER_META[pid]["bn"])
            nm.setStyleSheet("font-size:15px;font-weight:700;")
            hb.addWidget(nm, 1)
            cur = day_map.get(pid, "pending")
            for st, lbl, obj in [
                ("pending", "বাকি", ""),
                ("done", "আদায়", "statusDone"),
                ("jamaah", "জামাতে", "statusJamaah"),
                ("qaza", "কাযা", "statusQaza"),
            ]:
                b = QPushButton(lbl)
                if cur == st and obj:
                    b.setObjectName(obj)
                b.clicked.connect(lambda _c, p=pid, status=st: self._set_tr_status(p, status))
                hb.addWidget(b)
            self._tr_rows_lay.addWidget(row)

        self._weekly_bars.set_bars(s["daily_bars"])
        self._heatmap.set_month_map(s["month_map"])

    def _set_tr_status(self, pid: str, status: str) -> None:
        self.store.set_tracker_status(self._tracker_date.isoformat(), pid, status)
        self._render_tracker()
        self._render_dashboard()

    # ================= Settings =================
    def _refresh_settings_ui(self) -> None:
        c = self.store.get_config()
        for w in (self._set_district, self._set_school, self._set_hijri_off, self._set_notify, self._set_adhan, self._set_pre, self._set_vol, self._set_autostart, self._set_min_tray, self._set_trans, self._set_ar_size):
            w.blockSignals(True)
        idx = self._set_district.findData(c.get("district_id", "feni"))
        if idx >= 0:
            self._set_district.setCurrentIndex(idx)
        idx = self._set_school.findData(int(c.get("school", 1)))
        if idx >= 0:
            self._set_school.setCurrentIndex(idx)
        self._set_hijri_off.setValue(int(c.get("hijri_offset", 0)))
        self._set_notify.setChecked(bool(c.get("notifications_enabled", True)))
        self._set_adhan.setChecked(bool(c.get("adhan_enabled", True)))
        self._set_pre.setValue(int(c.get("pre_reminder_minutes", 10)))
        self._set_vol.setValue(int(float(c.get("volume", 0.85)) * 100))
        self._set_autostart.setChecked(bool(c.get("autostart", False)))
        self._set_min_tray.setChecked(bool(c.get("minimize_to_tray", True)))
        idx = self._set_trans.findData(c.get("quran_translation", "bn.bengali"))
        if idx >= 0:
            self._set_trans.setCurrentIndex(idx)
        self._set_ar_size.setValue(int(c.get("arabic_font_size", 24)))
        for w in (self._set_district, self._set_school, self._set_hijri_off, self._set_notify, self._set_adhan, self._set_pre, self._set_vol, self._set_autostart, self._set_min_tray, self._set_trans, self._set_ar_size):
            w.blockSignals(False)

        self._set_adhan_lbl.setText(self.audio.adhan_status()["label_bn"])
        cs = self.store.get_cache_stats()
        self._set_cache_lbl.setText(f"সংরক্ষিত: {to_bn(cs['prayer_days'])} দিনের সময়সূচি, {to_bn(cs['quran_surahs'])}টি সূরা")

    def _on_district_changed(self) -> None:
        self._save_and_refresh_prayer({"district_id": self._set_district.currentData()})

    def _on_school_changed(self) -> None:
        self._save_and_refresh_prayer({"school": int(self._set_school.currentData())})

    def _save_and_refresh_prayer(self, partial: Dict[str, Any]) -> None:
        self.store.update_config(partial)
        self._today_payload = self.prayers.build_day_payload(dt.date.today(), allow_network=False)
        self._viewed_payload = self._today_payload
        self._render_dashboard()
        self._render_prayers_view()
        self._fetch_prayer_async(0, force_online=True)

    def _choose_custom_adhan(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "আজানের অডিও নির্বাচন করুন", "", "Audio Files (*.mp3 *.wav *.ogg)")
        if path:
            self.store.update_config({"custom_adhan_path": path})
            self._refresh_settings_ui()

    def _clear_cache(self) -> None:
        self.store.clear_cache()
        self._refresh_settings_ui()
        QMessageBox.information(self, "ইবাদত", "অফলাইন ক্যাশ পরিষ্কার করা হয়েছে।")

    # ================= Background & Heartbeat =================
    def _fetch_prayer_async(self, offset: int, force_online: bool = False) -> None:
        self._prayer_offset = offset
        target = dt.date.today() + dt.timedelta(days=offset)

        def worker() -> None:
            if force_online:
                cfg = self.store.get_config()
                key = self.prayers._cache_key(target, str(cfg["district_id"]), int(cfg["method"]), int(cfg["school"]))
                self.store.set_cache("prayer_cache", key, {})
            payload = self.prayers.build_day_payload(target, allow_network=True)
            self.sig_prayer_loaded.emit(payload, offset)

        threading.Thread(target=worker, daemon=True).start()

    def _on_prayer_loaded(self, payload: Dict[str, Any], offset: int) -> None:
        if offset == 0:
            self._today_payload = payload
            self._render_dashboard()
        if offset == self._prayer_offset:
            self._viewed_payload = payload
            self._render_prayers_view()

    def _on_audio_state(self, state: Dict[str, Any]) -> None:
        if state["mode"] == "idle":
            self._audio_bar.hide()
            return
        self._audio_bar.show()
        self._ab_play.setText("❚❚" if state["playing"] else "▶")
        self._ab_title.setText(state["title"] or "অডিও")
        self._ab_sub.setText(state["error"] or state["subtitle"])

    def _on_adhan_downloaded(self, ok: bool, msg: str) -> None:
        if ok:
            self._refresh_settings_ui()
            self.notifier.send("ইবাদত", msg)

    def _tick(self) -> None:
        self.audio.poll()
        now = dt.datetime.now()
        if now.date() != self._today_date:
            self._today_date = now.date()
            self._fired_events.clear()
            self._today_payload = self.prayers.build_day_payload(self._today_date, allow_network=False)
            self._fetch_prayer_async(0)

        mins = self._today_payload.get("minutes", {})
        if not mins:
            return
        live = self.prayers.compute_live_state(mins, now)
        self._today_payload["live"] = live

        dist_bn = self._today_payload["district"]["bn"]
        self._sb_dist.setText(f"পরবর্তী ওয়াক্ত • {dist_bn}")
        self._sb_next_name.setText(f"{live['next_bn']} ({live['next_time_bn']})")
        self._sb_countdown.setText(live["countdown_bn"])
        self._hero_current.setText(f"✦ পরবর্তী নামাজ  •  চলমান: {live['current_bn']}")
        self._hero_next_bn.setText(live["next_bn"])
        self._hero_next_ar.setText(live["next_ar"])
        self._hero_meta.setText(f"শুরু: {live['next_time_bn']}  •  জেলা: {dist_bn}  •  {self._today_payload['hijri_bn']}")
        self._hero_countdown.setText(live["countdown_bn"])
        self._hero_progress.setValue(int(live["progress"] * 1000))
        self._dash_tiles["iftar"][1].setText(f"{live['fasting_label_bn']}: {live['fasting_countdown_bn']}")

        if live.get("in_prohibited_bn"):
            self._dash_prohib_txt.setText(f"⚠ {live['in_prohibited_bn']}")
            self._dash_prohib_banner.show()
        else:
            self._dash_prohib_banner.hide()

        self.tray.update(
            tooltip=f"ইবাদত ({dist_bn}) — পরবর্তী: {live['next_bn']} {live['countdown_bn']}",
            menu_label=f"পরবর্তী: {live['next_bn']} ({live['next_time_bn']}) • {live['countdown_bn']}",
        )
        self._check_alerts(now, mins)

    def _check_alerts(self, now: dt.datetime, mins: Dict[str, int]) -> None:
        cfg = self.store.get_config()
        now_min = now.hour * 60 + now.minute
        today_key = now.date().isoformat()
        pre_min = int(cfg.get("pre_reminder_minutes", 0) or 0)
        alerts = cfg.get("prayer_alerts", {})
        for p in OBLIGATORY_PRAYERS:
            p_min = mins.get(p)
            if p_min is None:
                continue
            p_bn = PRAYER_META[p]["bn"]
            p_cfg = alerts.get(p, {"notify": True, "adhan": True})
            sk = f"{today_key}|{p}|start"
            if now_min == p_min and now.second < 25 and sk not in self._fired_events:
                self._fired_events.add(sk)
                if cfg.get("notifications_enabled", True) and p_cfg.get("notify", True):
                    self.notifier.send(f"{p_bn} এর ওয়াক্ত শুরু হয়েছে", f"ইবাদত • এখন {p_bn}-এর নামাজের সময়।")
                if cfg.get("adhan_enabled", True) and p_cfg.get("adhan", True):
                    self.audio.play_adhan(f"{p_bn}-এর আজান")
            if pre_min > 0:
                rm = (p_min - pre_min) % 1440
                rk = f"{today_key}|{p}|pre{pre_min}"
                if now_min == rm and now.second < 25 and rk not in self._fired_events:
                    self._fired_events.add(rk)
                    if cfg.get("notifications_enabled", True) and p_cfg.get("notify", True):
                        self.notifier.send(f"{p_bn} শুরু হতে {to_bn(pre_min)} মিনিট বাকি", "নামাজের প্রস্তুতি ও ওজু করে নিন।")

    # ================= Window & Tray Controls =================
    def _toggle_window(self) -> None:
        if self.isVisible():
            self.hide()
        else:
            self.showNormal()
            self.activateWindow()
            self.raise_()

    def _navigate_from_tray(self, view: str) -> None:
        self.showNormal()
        self.activateWindow()
        self.raise_()
        self.switch_view(view)

    def closeEvent(self, event) -> None:
        if not self._force_quit and self.store.get_config().get("minimize_to_tray", True):
            event.ignore()
            self.hide()
            self.notifier.send("ইবাদত", "সিস্টেম ট্রে-তে ব্যাকগ্রাউন্ডে চলছে।", timeout=4)
            return
        self._cleanup()
        event.accept()

    def _full_quit(self) -> None:
        self._force_quit = True
        self._cleanup()
        QApplication.quit()

    def _cleanup(self) -> None:
        try:
            self.audio.stop()
        except Exception:
            pass
        try:
            self.tray.stop()
        except Exception:
            pass


def main() -> None:
    # Ensure crisp HiDPI scaling on Windows 10/11
    app = QApplication(sys.argv)
    app.setApplicationName("Ibadat")
    app.setQuitOnLastWindowClosed(False)
    app.setStyleSheet(QSS_THEME)
    minimized = "--minimized" in sys.argv
    win = IbadatWindow(start_minimized=minimized)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
