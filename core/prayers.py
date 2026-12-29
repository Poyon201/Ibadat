"""Prayer times engine using Aladhan API (Hanafi method) with offline astronomical fallback."""

from __future__ import annotations

import datetime as dt
import json
import math
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

from .config import ConfigStore
from .districts import get_district
from .utils import (
    BN_HIJRI_MONTHS,
    bearing_distance_to_kaaba_km,
    bn_direction_label,
    calculate_qibla_bearing,
    format_bn_date,
    format_bn_time_compact,
    format_countdown_bn,
    format_hijri_bn,
    gregorian_to_hijri_approx,
    minutes_to_hhmm,
    parse_hhmm,
    to_bn,
)

OBLIGATORY_PRAYERS = ["Fajr", "Dhuhr", "Asr", "Maghrib", "Isha"]

PRAYER_META: Dict[str, Dict[str, str]] = {
    "Fajr": {"bn": "ফজর", "ar": "الفجر", "rakat": "২ সুন্নাত + ২ ফরজ"},
    "Sunrise": {"bn": "সূর্যোদয়", "ar": "الشروق", "rakat": "নামাজ নিষিদ্ধ"},
    "Dhuhr": {"bn": "যোহর", "ar": "الظهر", "rakat": "৪ সুন্নাত + ৪ ফরজ + ২ সুন্নাত"},
    "Asr": {"bn": "আসর", "ar": "العصر", "rakat": "৪ সুন্নাত (গাইরে মুয়াক্কাদাহ) + ৪ ফরজ"},
    "Maghrib": {"bn": "মাগরিব", "ar": "المغرب", "rakat": "৩ ফরজ + ২ সুন্নাত"},
    "Isha": {"bn": "এশা", "ar": "العشاء", "rakat": "৪ ফরজ + ২ সুন্নাত + ৩ বিতর"},
}

METHOD_ANGLES = {
    1: (18.0, 18.0),    # Karachi (Bangladesh standard)
    2: (15.0, 15.0),    # ISNA
    3: (18.0, 17.0),    # Muslim World League
    4: (18.5, 90.0),    # Umm al-Qura (Isha = 90 min after Maghrib)
    5: (19.5, 17.5),    # Egyptian General Authority
}


def _d2r(d: float) -> float:
    return math.radians(d)


def _r2d(r: float) -> float:
    return math.degrees(r)


def _fix_angle(a: float) -> float:
    return a - 360.0 * math.floor(a / 360.0)


def _fix_hour(h: float) -> float:
    return h - 24.0 * math.floor(h / 24.0)


def _sun_position(jd: float) -> Tuple[float, float]:
    """Return (declination degrees, equation of time hours)."""
    d = jd - 2451545.0
    g = _fix_angle(357.529 + 0.98560028 * d)
    q = _fix_angle(280.459 + 0.98564736 * d)
    l = _fix_angle(q + 1.915 * math.sin(_d2r(g)) + 0.020 * math.sin(_d2r(2 * g)))
    e = 23.439 - 0.00000036 * d
    ra = _r2d(math.atan2(math.cos(_d2r(e)) * math.sin(_d2r(l)), math.cos(_d2r(l)))) / 15.0
    ra = _fix_hour(ra)
    eqt = q / 15.0 - ra
    decl = _r2d(math.asin(math.sin(_d2r(e)) * math.sin(_d2r(l))))
    return decl, eqt


def _julian_day(date: dt.date) -> float:
    y, m, d = date.year, date.month, date.day
    if m <= 2:
        y -= 1
        m += 12
    a = y // 100
    b = 2 - a + a // 4
    return int(365.25 * (y + 4716)) + int(30.6001 * (m + 1)) + d + b - 1524.5


def compute_offline_timings(
    date: dt.date,
    lat: float,
    lon: float,
    tz_offset: float = 6.0,
    method: int = 1,
    school: int = 1,
) -> Dict[str, int]:
    """Compute approximate prayer times (minutes from midnight) offline."""
    jd = _julian_day(date) - lon / (15.0 * 24.0)
    fajr_angle, isha_param = METHOD_ANGLES.get(method, (18.0, 18.0))
    asr_factor = 2.0 if school == 1 else 1.0

    def sun_angle_time(angle: float, time_seed: float, ccw: bool = False) -> float:
        decl, _ = _sun_position(jd + time_seed)
        mid = mid_day(time_seed)
        top = -math.sin(_d2r(angle)) - math.sin(_d2r(decl)) * math.sin(_d2r(lat))
        bot = math.cos(_d2r(decl)) * math.cos(_d2r(lat))
        val = max(-1.0, min(1.0, top / bot))
        t = _r2d(math.acos(val)) / 15.0
        return mid + (-t if ccw else t)

    def mid_day(time_seed: float) -> float:
        _, eqt = _sun_position(jd + time_seed)
        return _fix_hour(12.0 - eqt)

    def asr_time(factor: float, time_seed: float) -> float:
        decl, _ = _sun_position(jd + time_seed)
        angle = -_r2d(math.atan(1.0 / (factor + math.tan(_d2r(abs(lat - decl))))))
        return sun_angle_time(angle, time_seed, ccw=False)

    # One refinement pass is plenty for sub-minute agreement
    t_fajr = sun_angle_time(fajr_angle, 5 / 24.0, ccw=True)
    t_sunrise = sun_angle_time(0.833, 6 / 24.0, ccw=True)
    t_dhuhr = mid_day(12 / 24.0)
    t_asr = asr_time(asr_factor, 13 / 24.0)
    t_sunset = sun_angle_time(0.833, 18 / 24.0, ccw=False)
    if method == 4:
        t_isha = t_sunset + (isha_param / 60.0)
    else:
        t_isha = sun_angle_time(isha_param, 18 / 24.0, ccw=False)

    shift = tz_offset - lon / 15.0
    result = {}
    for name, hours in [
        ("Fajr", t_fajr),
        ("Sunrise", t_sunrise),
        ("Dhuhr", t_dhuhr),
        ("Asr", t_asr),
        ("Maghrib", t_sunset),
        ("Isha", t_isha),
    ]:
        result[name] = int(round((hours + shift) * 60.0)) % 1440
    # Slight safety margin matching Islamic Foundation practice
    result["Dhuhr"] = (result["Dhuhr"] + 1) % 1440
    return result


class PrayerService:
    """Fetches, caches, enriches, and evaluates daily prayer schedules."""

    def __init__(self, store: ConfigStore) -> None:
        self.store = store

    def _cache_key(self, date: dt.date, district_id: str, method: int, school: int) -> str:
        return f"{date.isoformat()}|{district_id}|m{method}|s{school}"

    def fetch_from_api(self, date: dt.date, lat: float, lon: float, method: int, school: int) -> Optional[Dict[str, Any]]:
        date_str = date.strftime("%d-%m-%Y")
        url = (
            f"https://api.aladhan.com/v1/timings/{date_str}"
            f"?latitude={lat}&longitude={lon}&method={method}&school={school}"
        )
        req = urllib.request.Request(url, headers={"User-Agent": "IbadatDesktop/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            if data.get("code") == 200 and "data" in data:
                return data["data"]
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
            return None
        return None

    def get_raw_day(self, date: dt.date, allow_network: bool = True) -> Tuple[Dict[str, int], Dict[str, Any], str]:
        cfg = self.store.get_config()
        district = get_district(cfg["district_id"])
        lat, lon = float(district["lat"]), float(district["lon"])
        method, school = int(cfg["method"]), int(cfg["school"])
        key = self._cache_key(date, str(district["id"]), method, school)

        cached = self.store.get_cache("prayer_cache", key)
        if cached and cached.get("timings"):
            raw_t = cached["timings"]
            minutes = {
                k: parse_hhmm(raw_t[k])
                for k in ("Fajr", "Sunrise", "Dhuhr", "Asr", "Maghrib", "Isha")
            }
            return minutes, cached.get("hijri", {}), "aladhan"

        if allow_network:
            api_data = self.fetch_from_api(date, lat, lon, method, school)
            if api_data and api_data.get("timings"):
                hijri_raw = api_data.get("date", {}).get("hijri", {})
                payload = {"timings": api_data["timings"], "hijri": hijri_raw}
                self.store.set_cache("prayer_cache", key, payload)
                minutes = {
                    k: parse_hhmm(api_data["timings"][k])
                    for k in ("Fajr", "Sunrise", "Dhuhr", "Asr", "Maghrib", "Isha")
                }
                return minutes, hijri_raw, "aladhan"

        # Offline astronomical fallback
        minutes = compute_offline_timings(date, lat, lon, tz_offset=6.0, method=method, school=school)
        hy, hm, hd = gregorian_to_hijri_approx(date)
        hijri_raw = {
            "day": str(hd),
            "month": {"number": hm, "en": ""},
            "year": str(hy),
        }
        return minutes, hijri_raw, "offline"

    def _apply_offsets(self, minutes: Dict[str, int], offsets: Dict[str, Any]) -> Dict[str, int]:
        out: Dict[str, int] = {}
        for k, v in minutes.items():
            off = int(offsets.get(k, 0) or 0)
            out[k] = (v + off) % 1440
        return out

    def build_day_payload(
        self,
        date: Optional[dt.date] = None,
        allow_network: bool = True,
    ) -> Dict[str, Any]:
        target_date = date or dt.date.today()
        cfg = self.store.get_config()
        district = get_district(cfg["district_id"])
        lat, lon = float(district["lat"]), float(district["lon"])

        raw_min, hijri_raw, source = self.get_raw_day(target_date, allow_network=allow_network)
        mins = self._apply_offsets(raw_min, cfg.get("offsets", {}))

        # Apply optional hijri offset
        hijri_offset = int(cfg.get("hijri_offset", 0) or 0)
        try:
            hy = int(hijri_raw.get("year", 1448))
            hm = int(hijri_raw.get("month", {}).get("number", 1))
            hd = int(hijri_raw.get("day", 1)) + hijri_offset
            if hd < 1:
                hd = 29
                hm = 12 if hm == 1 else hm - 1
            elif hd > 30:
                hd = 1
                hm = 1 if hm == 12 else hm + 1
            hijri_bn = format_hijri_bn(hy, hm, hd)
        except Exception:
            hy, hm, hd = gregorian_to_hijri_approx(target_date + dt.timedelta(days=hijri_offset))
            hijri_bn = format_hijri_bn(hy, hm, hd)

        # Derived times (Bangladesh Hanafi conventions)
        sehri_end = (mins["Fajr"] - 1) % 1440
        iftar = mins["Maghrib"]
        ishraq_start = (mins["Sunrise"] + 20) % 1440
        zawal_start = (mins["Dhuhr"] - 10) % 1440
        sunset_prohibited_start = (mins["Maghrib"] - 15) % 1440

        # Night duration from Maghrib to next Fajr
        night_len = (mins["Fajr"] + 1440 - mins["Maghrib"]) % 1440
        midnight = (mins["Maghrib"] + night_len // 2) % 1440
        tahajjud_best = (mins["Fajr"] - night_len // 3) % 1440

        prayers: List[Dict[str, Any]] = []
        end_map = {
            "Fajr": (mins["Sunrise"] - 1) % 1440,
            "Dhuhr": (mins["Asr"] - 1) % 1440,
            "Asr": (mins["Maghrib"] - 15) % 1440,
            "Maghrib": (mins["Isha"] - 1) % 1440,
            "Isha": (mins["Fajr"] - 1) % 1440,
        }
        for key in OBLIGATORY_PRAYERS:
            meta = PRAYER_META[key]
            prayers.append(
                {
                    "id": key,
                    "name_bn": meta["bn"],
                    "name_ar": meta["ar"],
                    "rakat": meta["rakat"],
                    "start_min": mins[key],
                    "end_min": end_map[key],
                    "start_hhmm": minutes_to_hhmm(mins[key]),
                    "end_hhmm": minutes_to_hhmm(end_map[key]),
                    "start_bn": format_bn_time_compact(mins[key]),
                    "end_bn": format_bn_time_compact(end_map[key]),
                }
            )

        prohibited = [
            {
                "id": "sunrise",
                "title_bn": "সূর্যোদয়ের সময়",
                "start_bn": format_bn_time_compact(mins["Sunrise"]),
                "end_bn": format_bn_time_compact(mins["Sunrise"] + 15),
                "start_min": mins["Sunrise"],
                "end_min": (mins["Sunrise"] + 15) % 1440,
                "desc_bn": "সূর্য ওঠার সময় থেকে প্রায় ১৫ মিনিট",
            },
            {
                "id": "zawal",
                "title_bn": "দ্বিপ্রহর (যাওয়াল)",
                "start_bn": format_bn_time_compact(zawal_start),
                "end_bn": format_bn_time_compact(mins["Dhuhr"]),
                "start_min": zawal_start,
                "end_min": mins["Dhuhr"],
                "desc_bn": "সূর্য ঠিক মাথার উপরে থাকার সময়",
            },
            {
                "id": "sunset",
                "title_bn": "সূর্যাস্তের সময়",
                "start_bn": format_bn_time_compact(sunset_prohibited_start),
                "end_bn": format_bn_time_compact(mins["Maghrib"]),
                "start_min": sunset_prohibited_start,
                "end_min": mins["Maghrib"],
                "desc_bn": "সূর্য অস্ত যাওয়ার প্রায় ১৫ মিনিট আগে (ওই দিনের আসর ব্যতীত)",
            },
        ]

        qibla_deg = calculate_qibla_bearing(lat, lon)
        qibla_km = bearing_distance_to_kaaba_km(lat, lon)

        # Evaluate countdown right now
        countdown = self.compute_live_state(mins)

        return {
            "date": target_date.isoformat(),
            "date_bn": format_bn_date(target_date),
            "hijri_bn": hijri_bn,
            "source": source,
            "source_bn": "Aladhan API (হানাফি)" if source == "aladhan" else "অফলাইন হিসাব (হানাফি)",
            "district": district,
            "method": int(cfg["method"]),
            "school": int(cfg["school"]),
            "minutes": mins,
            "prayers": prayers,
            "special": {
                "sehri_bn": format_bn_time_compact(sehri_end),
                "sehri_min": sehri_end,
                "iftar_bn": format_bn_time_compact(iftar),
                "iftar_min": iftar,
                "sunrise_bn": format_bn_time_compact(mins["Sunrise"]),
                "sunrise_min": mins["Sunrise"],
                "ishraq_bn": format_bn_time_compact(ishraq_start),
                "ishraq_min": ishraq_start,
                "tahajjud_bn": format_bn_time_compact(tahajjud_best),
                "tahajjud_min": tahajjud_best,
                "midnight_bn": format_bn_time_compact(midnight),
            },
            "prohibited": prohibited,
            "qibla": {
                "bearing": round(qibla_deg, 1),
                "bearing_bn": to_bn(f"{qibla_deg:.1f}°"),
                "direction_bn": bn_direction_label(qibla_deg),
                "distance_km_bn": to_bn(f"{int(round(qibla_km)):,}"),
            },
            "live": countdown,
        }

    def compute_live_state(self, mins: Dict[str, int], now: Optional[dt.datetime] = None) -> Dict[str, Any]:
        now = now or dt.datetime.now()
        now_sec = now.hour * 3600 + now.minute * 60 + now.second
        now_min = now_sec / 60.0

        # Next obligatory prayer
        next_prayer = None
        next_sec = None
        current_prayer = "Isha"

        for p in OBLIGATORY_PRAYERS:
            p_sec = mins[p] * 60
            if now_sec < p_sec and next_prayer is None:
                next_prayer = p
                next_sec = p_sec - now_sec
            if now_sec >= p_sec:
                current_prayer = p

        # If Sunrise < now < Dhuhr, show Ishraq/Duha phase (not Fajr active)
        in_prohibited = None
        if mins["Sunrise"] <= now_min < mins["Sunrise"] + 15:
            in_prohibited = "সূর্যোদয়ের নিষিদ্ধ সময় চলছে"
        elif (mins["Dhuhr"] - 10) <= now_min < mins["Dhuhr"]:
            in_prohibited = "দ্বিপ্রহর (যাওয়াল)-এর নিষিদ্ধ সময় চলছে"
        elif (mins["Maghrib"] - 15) <= now_min < mins["Maghrib"]:
            in_prohibited = "সূর্যাস্তের নিষিদ্ধ সময় চলছে"

        if next_prayer is None:
            next_prayer = "Fajr"
            next_sec = (mins["Fajr"] + 1440) * 60 - now_sec

        # Progress within current interval
        idx = OBLIGATORY_PRAYERS.index(next_prayer)
        prev_p = OBLIGATORY_PRAYERS[idx - 1]
        prev_sec = mins[prev_p] * 60
        target_sec = mins[next_prayer] * 60
        if idx == 0 and now_sec >= mins["Isha"] * 60:
            total_span = (mins["Fajr"] + 1440 - mins["Isha"]) * 60
            elapsed = now_sec - mins["Isha"] * 60
        elif idx == 0 and now_sec < mins["Fajr"] * 60:
            total_span = (mins["Fajr"] + 1440 - mins["Isha"]) * 60
            elapsed = now_sec + (1440 - mins["Isha"]) * 60
        else:
            total_span = max(1, target_sec - prev_sec)
            elapsed = max(0, now_sec - prev_sec)
        progress = max(0.0, min(1.0, elapsed / total_span))

        # Check current valid prayer window (Fajr ends at Sunrise)
        active_prayer_id = current_prayer
        active_label_bn = PRAYER_META[current_prayer]["bn"]
        if mins["Sunrise"] <= now_min < mins["Dhuhr"]:
            active_prayer_id = "Duha"
            active_label_bn = "ইশরাক / চাশত"

        # Sehri / Iftar countdown
        sehri_sec = ((mins["Fajr"] - 1) % 1440) * 60
        iftar_sec = mins["Maghrib"] * 60
        if now_sec < sehri_sec:
            fasting_label = "সেহরি শেষ হতে বাকি"
            fasting_rem = sehri_sec - now_sec
        elif now_sec < iftar_sec:
            fasting_label = "ইফতারের বাকি"
            fasting_rem = iftar_sec - now_sec
        else:
            fasting_label = "আগামীকাল সেহরি বাকি"
            fasting_rem = sehri_sec + 86400 - now_sec

        return {
            "current_id": active_prayer_id,
            "current_bn": active_label_bn,
            "next_id": next_prayer,
            "next_bn": PRAYER_META[next_prayer]["bn"],
            "next_ar": PRAYER_META[next_prayer]["ar"],
            "next_time_bn": format_bn_time_compact(mins[next_prayer]),
            "remaining_sec": int(next_sec),
            "countdown_bn": format_countdown_bn(int(next_sec)),
            "tray_label": f"{PRAYER_META[next_prayer]['bn']} {format_countdown_bn(int(next_sec))}",
            "progress": round(progress, 4),
            "in_prohibited_bn": in_prohibited,
            "fasting_label_bn": fasting_label,
            "fasting_countdown_bn": format_countdown_bn(int(fasting_rem)),
        }
