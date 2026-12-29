"""All 64 districts of Bangladesh with Bengali/English names, divisions, and coordinates."""

from __future__ import annotations

from typing import Dict, List, Optional

DISTRICTS: List[Dict[str, object]] = [
    # চট্টগ্রাম বিভাগ (Chattogram Division) - default Feni first
    {"id": "feni", "bn": "ফেনী", "en": "Feni", "division": "চট্টগ্রাম", "lat": 23.0159, "lon": 91.3976},
    {"id": "chattogram", "bn": "চট্টগ্রাম", "en": "Chattogram", "division": "চট্টগ্রাম", "lat": 22.3569, "lon": 91.7832},
    {"id": "coxsbazar", "bn": "কক্সবাজার", "en": "Cox's Bazar", "division": "চট্টগ্রাম", "lat": 21.4272, "lon": 92.0058},
    {"id": "cumilla", "bn": "কুমিল্লা", "en": "Cumilla", "division": "চট্টগ্রাম", "lat": 23.4607, "lon": 91.1809},
    {"id": "brahmanbaria", "bn": "ব্রাহ্মণবাড়িয়া", "en": "Brahmanbaria", "division": "চট্টগ্রাম", "lat": 23.9608, "lon": 91.1115},
    {"id": "chandpur", "bn": "চাঁদপুর", "en": "Chandpur", "division": "চট্টগ্রাম", "lat": 23.2333, "lon": 90.6712},
    {"id": "lakshmipur", "bn": "লক্ষ্মীপুর", "en": "Lakshmipur", "division": "চট্টগ্রাম", "lat": 22.9447, "lon": 90.8282},
    {"id": "noakhali", "bn": "নোয়াখালী", "en": "Noakhali", "division": "চট্টগ্রাম", "lat": 22.8696, "lon": 91.0994},
    {"id": "rangamati", "bn": "রাঙামাটি", "en": "Rangamati", "division": "চট্টগ্রাম", "lat": 22.6533, "lon": 92.1789},
    {"id": "khagrachhari", "bn": "খাগড়াছড়ি", "en": "Khagrachhari", "division": "চট্টগ্রাম", "lat": 23.1193, "lon": 91.9847},
    {"id": "bandarban", "bn": "বান্দরবান", "en": "Bandarban", "division": "চট্টগ্রাম", "lat": 22.1953, "lon": 92.2184},

    # ঢাকা বিভাগ (Dhaka Division)
    {"id": "dhaka", "bn": "ঢাকা", "en": "Dhaka", "division": "ঢাকা", "lat": 23.8103, "lon": 90.4125},
    {"id": "gazipur", "bn": "গাজীপুর", "en": "Gazipur", "division": "ঢাকা", "lat": 24.0023, "lon": 90.4264},
    {"id": "narayanganj", "bn": "নারায়ণগঞ্জ", "en": "Narayanganj", "division": "ঢাকা", "lat": 23.6238, "lon": 90.5000},
    {"id": "narsingdi", "bn": "নরসিংদী", "en": "Narsingdi", "division": "ঢাকা", "lat": 23.9322, "lon": 90.7151},
    {"id": "manikganj", "bn": "মানিকগঞ্জ", "en": "Manikganj", "division": "ঢাকা", "lat": 23.8644, "lon": 90.0047},
    {"id": "munshiganj", "bn": "মুন্সীগঞ্জ", "en": "Munshiganj", "division": "ঢাকা", "lat": 23.5422, "lon": 90.5305},
    {"id": "tangail", "bn": "টাঙ্গাইল", "en": "Tangail", "division": "ঢাকা", "lat": 24.2513, "lon": 89.9167},
    {"id": "kishoreganj", "bn": "কিশোরগঞ্জ", "en": "Kishoreganj", "division": "ঢাকা", "lat": 24.4449, "lon": 90.7766},
    {"id": "faridpur", "bn": "ফরিদপুর", "en": "Faridpur", "division": "ঢাকা", "lat": 23.6071, "lon": 89.8429},
    {"id": "gopalganj", "bn": "গোপালগঞ্জ", "en": "Gopalganj", "division": "ঢাকা", "lat": 23.0051, "lon": 89.8266},
    {"id": "madaripur", "bn": "মাদারীপুর", "en": "Madaripur", "division": "ঢাকা", "lat": 23.1641, "lon": 90.1897},
    {"id": "rajbari", "bn": "রাজবাড়ী", "en": "Rajbari", "division": "ঢাকা", "lat": 23.7574, "lon": 89.6445},
    {"id": "shariatpur", "bn": "শরীয়তপুর", "en": "Shariatpur", "division": "ঢাকা", "lat": 23.2423, "lon": 90.4348},

    # সিলেট বিভাগ (Sylhet Division)
    {"id": "sylhet", "bn": "সিলেট", "en": "Sylhet", "division": "সিলেট", "lat": 24.8949, "lon": 91.8687},
    {"id": "moulvibazar", "bn": "মৌলভীবাজার", "en": "Moulvibazar", "division": "সিলেট", "lat": 24.4829, "lon": 91.7774},
    {"id": "habiganj", "bn": "হবিগঞ্জ", "en": "Habiganj", "division": "সিলেট", "lat": 24.3745, "lon": 91.4155},
    {"id": "sunamganj", "bn": "সুনামগঞ্জ", "en": "Sunamganj", "division": "সিলেট", "lat": 25.0658, "lon": 91.3950},

    # রাজশাহী বিভাগ (Rajshahi Division)
    {"id": "rajshahi", "bn": "রাজশাহী", "en": "Rajshahi", "division": "রাজশাহী", "lat": 24.3745, "lon": 88.6042},
    {"id": "bogura", "bn": "বগুড়া", "en": "Bogura", "division": "রাজশাহী", "lat": 24.8465, "lon": 89.3773},
    {"id": "pabna", "bn": "পাবনা", "en": "Pabna", "division": "রাজশাহী", "lat": 24.0064, "lon": 89.2372},
    {"id": "sirajganj", "bn": "সিরাজগঞ্জ", "en": "Sirajganj", "division": "রাজশাহী", "lat": 24.4534, "lon": 89.7007},
    {"id": "natore", "bn": "নাটোর", "en": "Natore", "division": "রাজশাহী", "lat": 24.4206, "lon": 89.0006},
    {"id": "naogaon", "bn": "নওগাঁ", "en": "Naogaon", "division": "রাজশাহী", "lat": 24.7936, "lon": 88.9318},
    {"id": "joypurhat", "bn": "জয়পুরহাট", "en": "Joypurhat", "division": "রাজশাহী", "lat": 25.0968, "lon": 89.0227},
    {"id": "chapainawabganj", "bn": "চাঁপাইনবাবগঞ্জ", "en": "Chapainawabganj", "division": "রাজশাহী", "lat": 24.5965, "lon": 88.2775},

    # খুলনা বিভাগ (Khulna Division)
    {"id": "khulna", "bn": "খুলনা", "en": "Khulna", "division": "খুলনা", "lat": 22.8456, "lon": 89.5403},
    {"id": "jashore", "bn": "যশোর", "en": "Jashore", "division": "খুলনা", "lat": 23.1664, "lon": 89.2081},
    {"id": "satkhira", "bn": "সাতক্ষীরা", "en": "Satkhira", "division": "খুলনা", "lat": 22.7185, "lon": 89.0705},
    {"id": "bagerhat", "bn": "বাগেরহাট", "en": "Bagerhat", "division": "খুলনা", "lat": 22.6516, "lon": 89.7859},
    {"id": "kushtia", "bn": "কুষ্টিয়া", "en": "Kushtia", "division": "খুলনা", "lat": 23.9013, "lon": 89.1205},
    {"id": "jhenaidah", "bn": "ঝিনাইদহ", "en": "Jhenaidah", "division": "খুলনা", "lat": 23.5448, "lon": 89.1539},
    {"id": "chuadanga", "bn": "চুয়াডাঙ্গা", "en": "Chuadanga", "division": "খুলনা", "lat": 23.6402, "lon": 88.8418},
    {"id": "meherpur", "bn": "মেহেরপুর", "en": "Meherpur", "division": "খুলনা", "lat": 23.7622, "lon": 88.6318},
    {"id": "magura", "bn": "মাগুরা", "en": "Magura", "division": "খুলনা", "lat": 23.4873, "lon": 89.4199},
    {"id": "narail", "bn": "নড়াইল", "en": "Narail", "division": "খুলনা", "lat": 23.1725, "lon": 89.5127},

    # বরিশাল বিভাগ (Barishal Division)
    {"id": "barishal", "bn": "বরিশাল", "en": "Barishal", "division": "বরিশাল", "lat": 22.7010, "lon": 90.3535},
    {"id": "bhola", "bn": "ভোলা", "en": "Bhola", "division": "বরিশাল", "lat": 22.6859, "lon": 90.6482},
    {"id": "patuakhali", "bn": "পটুয়াখালী", "en": "Patuakhali", "division": "বরিশাল", "lat": 22.3596, "lon": 90.3299},
    {"id": "pirojpur", "bn": "পিরোজপুর", "en": "Pirojpur", "division": "বরিশাল", "lat": 22.5841, "lon": 89.9720},
    {"id": "barguna", "bn": "বরগুনা", "en": "Barguna", "division": "বরিশাল", "lat": 22.1592, "lon": 90.1256},
    {"id": "jhalokathi", "bn": "ঝালকাঠি", "en": "Jhalokathi", "division": "বরিশাল", "lat": 22.6406, "lon": 90.1987},

    # রংপুর বিভাগ (Rangpur Division)
    {"id": "rangpur", "bn": "রংপুর", "en": "Rangpur", "division": "রংপুর", "lat": 25.7439, "lon": 89.2752},
    {"id": "dinajpur", "bn": "দিনাজপুর", "en": "Dinajpur", "division": "রংপুর", "lat": 25.6217, "lon": 88.6355},
    {"id": "gaibandha", "bn": "গাইবান্ধা", "en": "Gaibandha", "division": "রংপুর", "lat": 25.3288, "lon": 89.5281},
    {"id": "kurigram", "bn": "কুড়িগ্রাম", "en": "Kurigram", "division": "রংপুর", "lat": 25.8054, "lon": 89.6362},
    {"id": "lalmonirhat", "bn": "লালমনিরহাট", "en": "Lalmonirhat", "division": "রংপুর", "lat": 25.9923, "lon": 89.2847},
    {"id": "nilphamari", "bn": "নীলফামারী", "en": "Nilphamari", "division": "রংপুর", "lat": 25.9318, "lon": 88.8560},
    {"id": "panchagarh", "bn": "পঞ্চগড়", "en": "Panchagarh", "division": "রংপুর", "lat": 26.3411, "lon": 88.5542},
    {"id": "thakurgaon", "bn": "ঠাকুরগাঁও", "en": "Thakurgaon", "division": "রংপুর", "lat": 26.0337, "lon": 88.4617},

    # ময়মনসিংহ বিভাগ (Mymensingh Division)
    {"id": "mymensingh", "bn": "ময়মনসিংহ", "en": "Mymensingh", "division": "ময়মনসিংহ", "lat": 24.7471, "lon": 90.4203},
    {"id": "jamalpur", "bn": "জামালপুর", "en": "Jamalpur", "division": "ময়মনসিংহ", "lat": 24.9375, "lon": 89.9378},
    {"id": "netrokona", "bn": "নেত্রকোণা", "en": "Netrokona", "division": "ময়মনসিংহ", "lat": 24.8710, "lon": 90.7277},
    {"id": "sherpur", "bn": "শেরপুর", "en": "Sherpur", "division": "ময়মনসিংহ", "lat": 25.0205, "lon": 90.0153},
]

_BY_ID: Dict[str, Dict[str, object]] = {str(d["id"]): d for d in DISTRICTS}


def get_district(district_id: str) -> Dict[str, object]:
    """Return district metadata by id, falling back to Feni."""
    return _BY_ID.get(district_id, _BY_ID["feni"])


def get_all_districts() -> List[Dict[str, object]]:
    """Return all 64 districts."""
    return DISTRICTS
