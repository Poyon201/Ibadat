"""Luxury obsidian black & matte gold QSS stylesheet for PyQt6 Ibadat."""

QSS_THEME = """
QWidget {
    background-color: #07080a;
    color: #f4f0e6;
    font-family: "Nirmala UI", "Noto Sans Bengali", "Segoe UI", "Mukti", sans-serif;
    font-size: 13px;
}

QMainWindow {
    background-color: #07080a;
}

/* Sidebar */
#sidebar {
    background-color: #090b0f;
    border-right: 1px solid rgba(212, 175, 55, 0.22);
}

#brandTitle {
    color: #edd078;
    font-size: 20px;
    font-weight: 700;
    background: transparent;
}

#brandSub {
    color: #777268;
    font-size: 11px;
    letter-spacing: 2px;
    background: transparent;
}

QPushButton#navBtn {
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 10px;
    color: #a39e92;
    font-size: 13.5px;
    font-weight: 500;
    padding: 10px 14px;
    text-align: left;
}

QPushButton#navBtn:hover {
    background-color: rgba(255, 255, 255, 0.04);
    color: #f4f0e6;
}

QPushButton#navBtn:checked {
    background-color: rgba(212, 175, 55, 0.14);
    border: 1px solid rgba(212, 175, 55, 0.42);
    color: #edd078;
    font-weight: 700;
}

/* Cards */
QFrame#card {
    background-color: #101319;
    border: 1px solid rgba(212, 175, 55, 0.18);
    border-radius: 16px;
}

QFrame#heroCard {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #151923, stop:1 #0b0d12);
    border: 1px solid rgba(212, 175, 55, 0.42);
    border-radius: 20px;
}

QFrame#statTile {
    background-color: #101319;
    border: 1px solid rgba(212, 175, 55, 0.18);
    border-radius: 13px;
}

QFrame#prohibitedCard {
    background-color: #1a1114;
    border: 1px solid rgba(223, 105, 105, 0.34);
    border-radius: 14px;
}

QFrame#prohibitedBanner {
    background-color: #241316;
    border: 1px solid rgba(223, 105, 105, 0.45);
    border-radius: 12px;
}

QFrame#prayerRow {
    background-color: #13161e;
    border: 1px solid rgba(255, 255, 255, 0.06);
    border-radius: 12px;
}

QFrame#prayerRowNext {
    background-color: rgba(212, 175, 55, 0.12);
    border: 1px solid rgba(212, 175, 55, 0.45);
    border-radius: 12px;
}

QFrame#miniPrayer {
    background-color: rgba(212, 175, 55, 0.09);
    border: 1px solid rgba(212, 175, 55, 0.25);
    border-radius: 13px;
}

QFrame#audioBar {
    background-color: #0c0e14;
    border-top: 1px solid rgba(212, 175, 55, 0.38);
}

QLabel {
    background: transparent;
}

QLabel#pageTitle {
    font-size: 23px;
    font-weight: 700;
    color: #f4f0e6;
}

QLabel#pageSub {
    font-size: 13px;
    color: #a39e92;
}

QLabel#sectionTitle {
    font-size: 15px;
    font-weight: 700;
    color: #edd078;
}

QLabel#muted {
    color: #8f8a7f;
    font-size: 12px;
}

QLabel#gold {
    color: #edd078;
}

QLabel#heroName {
    font-size: 36px;
    font-weight: 700;
    color: #f4f0e6;
}

QLabel#heroArabic {
    font-family: "Traditional Arabic", "Noto Naskh Arabic", "Segoe UI", serif;
    font-size: 28px;
    color: #d4af37;
}

QLabel#heroCountdown {
    font-size: 40px;
    font-weight: 700;
    color: #edd078;
}

QLabel#tileValue {
    font-size: 19px;
    font-weight: 700;
    color: #f4f0e6;
}

QLabel#arabicText {
    font-family: "Traditional Arabic", "Noto Naskh Arabic", "Scheherazade New", "Segoe UI", serif;
    color: #f4f0e6;
}

QLabel#banglaSerif {
    font-family: "Nirmala UI", "Noto Serif Bengali", "Noto Sans Bengali", serif;
    color: #e2ddd2;
}

/* Buttons */
QPushButton {
    background-color: #171b24;
    border: 1px solid rgba(212, 175, 55, 0.22);
    border-radius: 9px;
    color: #f4f0e6;
    padding: 7px 14px;
    font-weight: 500;
}

QPushButton:hover {
    background-color: rgba(212, 175, 55, 0.14);
    border-color: rgba(212, 175, 55, 0.45);
    color: #edd078;
}

QPushButton#goldBtn {
    background-color: #d4af37;
    border: 1px solid #edd078;
    color: #090a0c;
    font-weight: 700;
}

QPushButton#goldBtn:hover {
    background-color: #edd078;
    color: #07080a;
}

QPushButton#chipBtn {
    border-radius: 14px;
    padding: 5px 13px;
    font-size: 12px;
    background-color: #11141b;
    border: 1px solid rgba(255, 255, 255, 0.08);
    color: #a39e92;
}

QPushButton#chipBtn:checked {
    background-color: rgba(212, 175, 55, 0.18);
    border-color: rgba(212, 175, 55, 0.5);
    color: #edd078;
    font-weight: 700;
}

QPushButton#statusDone {
    background-color: rgba(52, 184, 132, 0.16);
    border-color: #34b884;
    color: #46d49b;
    font-weight: 700;
}

QPushButton#statusJamaah {
    background-color: rgba(212, 175, 55, 0.20);
    border-color: #edd078;
    color: #edd078;
    font-weight: 700;
}

QPushButton#statusQaza {
    background-color: rgba(226, 169, 75, 0.18);
    border-color: #e2a94b;
    color: #f0be67;
    font-weight: 700;
}

QPushButton#dangerBtn {
    background-color: rgba(223, 105, 105, 0.14);
    border-color: rgba(223, 105, 105, 0.42);
    color: #f29494;
}

/* Inputs & Combos */
QLineEdit, QComboBox, QSpinBox {
    background-color: #101319;
    border: 1px solid rgba(212, 175, 55, 0.24);
    border-radius: 9px;
    color: #f4f0e6;
    padding: 7px 11px;
    selection-background-color: #d4af37;
    selection-color: #07080a;
}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus {
    border-color: #edd078;
}

QComboBox::drop-down {
    border: none;
    width: 24px;
}

QComboBox QAbstractItemView {
    background-color: #11141b;
    border: 1px solid rgba(212, 175, 55, 0.35);
    color: #f4f0e6;
    selection-background-color: rgba(212, 175, 55, 0.25);
    selection-color: #edd078;
}

QCheckBox {
    spacing: 8px;
    color: #e2ddd2;
}

QCheckBox::indicator {
    width: 18px;
    height: 18px;
    border-radius: 5px;
    border: 1px solid rgba(212, 175, 55, 0.42);
    background-color: #101319;
}

QCheckBox::indicator:checked {
    background-color: #d4af37;
    border-color: #edd078;
}

/* Progress bar */
QProgressBar {
    background-color: rgba(255, 255, 255, 0.08);
    border: none;
    border-radius: 3px;
    max-height: 6px;
    min-height: 6px;
}

QProgressBar::chunk {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #9c7f24, stop:1 #edd078);
    border-radius: 3px;
}

/* Sliders */
QSlider::groove:horizontal {
    height: 5px;
    background: rgba(255, 255, 255, 0.12);
    border-radius: 3px;
}

QSlider::sub-page:horizontal {
    background: #d4af37;
    border-radius: 3px;
}

QSlider::handle:horizontal {
    background: #edd078;
    width: 14px;
    height: 14px;
    margin: -5px 0;
    border-radius: 7px;
}

/* ScrollArea & ScrollBars */
QScrollArea {
    border: none;
    background: transparent;
}

QScrollBar:vertical {
    background: transparent;
    width: 8px;
    margin: 2px;
}

QScrollBar::handle:vertical {
    background: rgba(212, 175, 55, 0.28);
    border-radius: 4px;
    min-height: 28px;
}

QScrollBar::handle:vertical:hover {
    background: rgba(212, 175, 55, 0.50);
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

QScrollBar:horizontal {
    height: 0px;
}
"""
