"""Utility helpers for Bengali formatting, time math, Hijri fallback, and Qibla bearing."""

from __future__ import annotations

import datetime as dt
import math
from typing import Tuple

BN_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")

BN_WEEKDAYS = {
    0: "সোমবার",
    1: "মঙ্গলবার",
    2: "বুধবার",
    3: "বৃহস্পতিবার",
    4: "শুক্রবার",
    5: "শনিবার",
    6: "রবিবার",
}

BN_MONTHS = {
    1: "জানুয়ারি",
    2: "ফেব্রুয়ারি",
    3: "মার্চ",
    4: "এপ্রিল",
    5: "মে",
    6: "জুন",
    7: "জুলাই",
    8: "আগস্ট",
    9: "সেপ্টেম্বর",
    10: "অক্টোবর",
    11: "নভেম্বর",
    12: "ডিসেম্বর",
}

BN_HIJRI_MONTHS = {
    1: "মুহাররম",
    2: "সফর",
    3: "রবিউল আউয়াল",
    4: "রবিউস সানি",
    5: "জুমাদাল উলা",
    6: "জুমাদাস সানি",
    7: "রজব",
    8: "শাবান",
    9: "রমজান",
    10: "শাওয়াল",
    11: "জিলকদ",
    12: "জিলহজ",
}


def to_bn(value: object) -> str:
    """Convert ASCII digits in any value to Bengali digits."""
    return str(value).translate(BN_DIGITS)


def format_bn_date(date: dt.date) -> str:
    """Format a Gregorian date in natural Bengali."""
    day = to_bn(date.day)
    month = BN_MONTHS.get(date.month, "")
    year = to_bn(date.year)
    weekday = BN_WEEKDAYS.get(date.weekday(), "")
    return f"{weekday}, {day} {month} {year}"


def format_bn_time_12h(minutes_from_midnight: float, use_bn_period: bool = True) -> str:
    """Format minutes-from-midnight (0..1439) into 12-hour Bengali clock string."""
    total = int(round(minutes_from_midnight)) % 1440
    h24 = total // 60
    m = total % 60
    h12 = h24 % 12
    if h12 == 0:
        h12 = 12
    if use_bn_period:
        if h24 < 4:
            period = "রাত"
        elif h24 < 6:
            period = "ভোর"
        elif h24 < 12:
            period = "সকাল"
        elif h24 < 15:
            period = "দুপুর"
        elif h24 < 18:
            period = "বিকেল"
        elif h24 < 20:
            period = "সন্ধ্যা"
        else:
            period = "রাত"
        return f"{period} {to_bn(f'{h12:02d}:{m:02d}')}"
    suffix = "AM" if h24 < 12 else "PM"
    return f"{to_bn(f'{h12:02d}:{m:02d}')} {suffix}"


def format_bn_time_compact(minutes_from_midnight: float) -> str:
    """Format minutes-from-midnight as '০৪:০৫ PM' in Bengali digits."""
    total = int(round(minutes_from_midnight)) % 1440
    h24 = total // 60
    m = total % 60
    h12 = h24 % 12 or 12
    suffix = "AM" if h24 < 12 else "PM"
    return f"{to_bn(f'{h12:02d}:{m:02d}')} {suffix}"


def format_countdown_bn(total_seconds: int) -> str:
    """Format remaining seconds as Bengali HH:MM:SS."""
    s = max(0, int(total_seconds))
    h = s // 3600
    m = (s % 3600) // 60
    sec = s % 60
    return to_bn(f"{h:02d}:{m:02d}:{sec:02d}")


def parse_hhmm(time_str: str) -> int:
    """Parse 'HH:MM' (stripping timezone tags like '(+06)') into minutes from midnight."""
    cleaned = str(time_str).strip().split(" ")[0]
    parts = cleaned.split(":")
    h = int(parts[0]) % 24
    m = int(parts[1]) % 60
    return h * 60 + m


def minutes_to_hhmm(minutes_from_midnight: float) -> str:
    """Format minutes from midnight as 24-hour 'HH:MM'."""
    total = int(round(minutes_from_midnight)) % 1440
    return f"{total // 60:02d}:{total % 60:02d}"


def gregorian_to_hijri_approx(date: dt.date) -> Tuple[int, int, int]:
    """Tabular Islamic calendar conversion (used when offline)."""
    d, m, y = date.day, date.month, date.year
    if m < 3:
        y -= 1
        m += 12
    a = y // 100
    b = 2 - a + (a // 4)
    jd = int(365.25 * (y + 4716)) + int(30.6001 * (m + 1)) + d + b - 1524
    l = jd - 1948440 + 10632
    n = (l - 1) // 10631
    l = l - 10631 * n + 354
    j = ((10985 - l) // 5316) * ((50 * l) // 17719) + (l // 5670) * ((43 * l) // 15238)
    l = l - ((30 - j) // 15) * ((17719 * j) // 50) - (j // 16) * ((15238 * j) // 43) + 29
    h_month = (24 * l) // 709
    h_day = l - (709 * h_month) // 24
    h_year = 30 * n + j - 30
    return h_year, h_month, h_day


def format_hijri_bn(h_year: int, h_month: int, h_day: int) -> str:
    """Format Hijri date tuple in Bengali."""
    m_name = BN_HIJRI_MONTHS.get(h_month, "")
    return f"{to_bn(h_day)} {m_name} {to_bn(h_year)} হিজরি"


def calculate_qibla_bearing(lat: float, lon: float) -> float:
    """Calculate clockwise bearing from North (degrees) to the Kaaba in Makkah."""
    kaaba_lat = math.radians(21.422487)
    kaaba_lon = math.radians(39.826206)
    lat_r = math.radians(lat)
    dlon = kaaba_lon - math.radians(lon)
    x = math.sin(dlon)
    y = math.cos(lat_r) * math.tan(kaaba_lat) - math.sin(lat_r) * math.cos(dlon)
    bearing = math.degrees(math.atan2(x, y))
    return (bearing + 360.0) % 360.0


def bearing_distance_to_kaaba_km(lat: float, lon: float) -> float:
    """Great-circle distance in km to the Kaaba."""
    r = 6371.0
    lat1, lon1 = math.radians(lat), math.radians(lon)
    lat2, lon2 = math.radians(21.422487), math.radians(39.826206)
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return r * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def bn_direction_label(bearing: float) -> str:
    """Return Bengali compass direction label for a bearing in degrees."""
    dirs = [
        "উত্তর",
        "উত্তর-পূর্ব",
        "পূর্ব",
        "দক্ষিণ-পূর্ব",
        "দক্ষিণ",
        "দক্ষিণ-পশ্চিম",
        "পশ্চিম",
        "উত্তর-পশ্চিম",
    ]
    idx = int(((bearing + 22.5) % 360) // 45)
    return dirs[idx]
