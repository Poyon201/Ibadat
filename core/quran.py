"""Al-Quran module: all 114 Surahs metadata, offline seed, AlQuran Cloud API & SQLite cache."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

from .config import ConfigStore

# (number, name_bn, name_ar, name_en, meaning_bn, ayahs, type_bn)
SURAHS_RAW = [
    (1, "আল-ফাতিহা", "الفاتحة", "Al-Fatihah", "সূচনা", 7, "মক্কী"),
    (2, "আল-বাকারা", "البقرة", "Al-Baqarah", "বকনা-বাছুর", 286, "মাদানী"),
    (3, "আলে-ইমরান", "آل عمران", "Aal-E-Imran", "ইমরানের পরিবার", 200, "মাদানী"),
    (4, "আন-নিসা", "النساء", "An-Nisa", "নারী", 176, "মাদানী"),
    (5, "আল-মায়িদাহ", "المائدة", "Al-Ma'idah", "খাদ্য পরিবেশিত টেবিল", 120, "মাদানী"),
    (6, "আল-আনআম", "الأنعام", "Al-An'am", "গৃহপালিত পশু", 165, "মক্কী"),
    (7, "আল-আরাফ", "الأعراف", "Al-A'raf", "উঁচু স্থানসমূহ", 206, "মক্কী"),
    (8, "আল-আনফাল", "الأنفال", "Al-Anfal", "যুদ্ধলব্ধ সম্পদ", 75, "মাদানী"),
    (9, "আত-তাওবাহ", "التوبة", "At-Tawbah", "অনুশোচনা", 129, "মাদানী"),
    (10, "ইউনুস", "يونس", "Yunus", "নবী ইউনুস", 109, "মক্কী"),
    (11, "হুদ", "هود", "Hud", "নবী হুদ", 123, "মক্কী"),
    (12, "ইউসুফ", "يوسف", "Yusuf", "নবী ইউসুফ", 111, "মক্কী"),
    (13, "আর-রাদ", "الرعد", "Ar-Ra'd", "বজ্রনাদ", 43, "মাদানী"),
    (14, "ইবরাহিম", "إبراهيم", "Ibrahim", "নবী ইবরাহিম", 52, "মক্কী"),
    (15, "আল-হিজর", "الحجر", "Al-Hijr", "পাথুরে উপত্যকা", 99, "মক্কী"),
    (16, "আন-নাহল", "النحل", "An-Nahl", "মৌমাছি", 128, "মক্কী"),
    (17, "বনি ইসরাইল", "الإسراء", "Al-Isra", "নৈশ ভ্রমণ", 111, "মক্কী"),
    (18, "আল-কাহফ", "الكهف", "Al-Kahf", "গুহা", 110, "মক্কী"),
    (19, "মারইয়াম", "مريم", "Maryam", "মারইয়াম", 98, "মক্কী"),
    (20, "ত্বা-হা", "طه", "Ta-Ha", "ত্বা-হা", 135, "মক্কী"),
    (21, "আল-আম্বিয়া", "الأنبياء", "Al-Anbiya", "নবীগণ", 112, "মক্কী"),
    (22, "আল-হাজ্জ", "الحج", "Al-Hajj", "হজ", 78, "মাদানী"),
    (23, "আল-মুমিনুন", "المؤمنون", "Al-Mu'minun", "মুমিনগণ", 118, "মক্কী"),
    (24, "আন-নূর", "النور", "An-Nur", "আলো", 64, "মাদানী"),
    (25, "আল-ফুরকান", "الفرقان", "Al-Furqan", "সত্য-মিথ্যার পার্থক্যকারী", 77, "মক্কী"),
    (26, "আশ-শুআরা", "الشعراء", "Ash-Shu'ara", "কবিগণ", 227, "মক্কী"),
    (27, "আন-নামল", "النمل", "An-Naml", "পিপীলিকা", 93, "মক্কী"),
    (28, "আল-কাসাস", "القصص", "Al-Qasas", "কাহিনী", 88, "মক্কী"),
    (29, "আল-আনকাবুত", "العنكبوت", "Al-Ankabut", "মাকড়সা", 69, "মক্কী"),
    (30, "আর-রূম", "الروم", "Ar-Rum", "রোমান জাতি", 60, "মক্কী"),
    (31, "লুকমান", "لقمان", "Luqman", "লুকমান", 34, "মক্কী"),
    (32, "আস-সাজদাহ", "السجدة", "As-Sajdah", "সিজদা", 30, "মক্কী"),
    (33, "আল-আহযাব", "الأحزاب", "Al-Ahzab", "জোট", 73, "মাদানী"),
    (34, "সাবা", "سبأ", "Saba", "সাবা", 54, "মক্কী"),
    (35, "ফাতির", "فاطر", "Fatir", "আদি স্রষ্টা", 45, "মক্কী"),
    (36, "ইয়াসীন", "يس", "Ya-Sin", "ইয়াসীন", 83, "মক্কী"),
    (37, "আস-সাফফাত", "الصافات", "As-Saffat", "সারিবদ্ধভাবে দণ্ডায়মান", 182, "মক্কী"),
    (38, "ছোয়াদ", "ص", "Sad", "ছোয়াদ", 88, "মক্কী"),
    (39, "আয-যুমার", "الزمر", "Az-Zumar", "দলবদ্ধ জনতা", 75, "মক্কী"),
    (40, "গাফির", "غافر", "Ghafir", "ক্ষমাকারী", 85, "মক্কী"),
    (41, "ফুসসিলাত", "فصلت", "Fussilat", "সুস্পষ্ট বিবরণ", 54, "মক্কী"),
    (42, "আশ-শূরা", "الشورى", "Ash-Shura", "পরামর্শ", 53, "মক্কী"),
    (43, "আয-যুখরুফ", "الزخرف", "Az-Zukhruf", "সোনাদানা", 89, "মক্কী"),
    (44, "আদ-দুখান", "الدخان", "Ad-Dukhan", "ধোঁয়া", 59, "মক্কী"),
    (45, "আল-জাসিয়াহ", "الجاثية", "Al-Jathiyah", "নতজানু", 37, "মক্কী"),
    (46, "আল-আহকাফ", "الأحقاف", "Al-Ahqaf", "বালুর পাহাড়", 35, "মক্কী"),
    (47, "মুহাম্মদ", "محمد", "Muhammad", "মুহাম্মদ (সা.)", 38, "মাদানী"),
    (48, "আল-ফাতহ", "الفتح", "Al-Fath", "বিজয়", 29, "মাদানী"),
    (49, "আল-হুজুরাত", "الحجرات", "Al-Hujurat", "বাসগৃহসমূহ", 18, "মাদানী"),
    (50, "ক্বাফ", "ق", "Qaf", "ক্বাফ", 45, "মক্কী"),
    (51, "আয-যারিয়াত", "الذاريات", "Adh-Dhariyat", "বিক্ষেপকারী বাতাস", 60, "মক্কী"),
    (52, "আত-তূর", "الطور", "At-Tur", "পাহাড়", 49, "মক্কী"),
    (53, "আন-নাজম", "النجم", "An-Najm", "তারা", 62, "মক্কী"),
    (54, "আল-কামার", "القمر", "Al-Qamar", "চাঁদ", 55, "মক্কী"),
    (55, "আর-রহমান", "الرحمن", "Ar-Rahman", "পরম করুণাময়", 78, "মাদানী"),
    (56, "আল-ওয়াকিয়াহ", "الواقعة", "Al-Waqi'ah", "নিশ্চিত ঘটনা", 96, "মক্কী"),
    (57, "আল-হাদীদ", "الحديد", "Al-Hadid", "লোহা", 29, "মাদানী"),
    (58, "আল-মুজাদালাহ", "المجادلة", "Al-Mujadilah", "অনুযোগকারিণী", 22, "মাদানী"),
    (59, "আল-হাশর", "الحشر", "Al-Hashr", "সমাবেশ", 24, "মাদানী"),
    (60, "আল-মুমতাহিনাহ", "الممتحنة", "Al-Mumtahanah", "নারী, যাকে পরীক্ষা করা হবে", 13, "মাদানী"),
    (61, "আস-সাফ", "الصف", "As-Saff", "সারিবদ্ধ সৈন্যদল", 14, "মাদানী"),
    (62, "আল-জুমুআহ", "الجمعة", "Al-Jumu'ah", "সম্মেলন/শুক্রবার", 11, "মাদানী"),
    (63, "আল-মুনাফিকুন", "المنافقون", "Al-Munafiqun", "কপট বিশ্বাসীগণ", 11, "মাদানী"),
    (64, "আত-তাগাবুন", "التغابن", "At-Taghabun", "মোহ অপসারণ", 18, "মাদানী"),
    (65, "আত-তালাক", "الطلاق", "At-Talaq", "তালাক", 12, "মাদানী"),
    (66, "আত-তাহরীম", "التحريم", "At-Tahrim", "নিষিদ্ধকরণ", 12, "মাদানী"),
    (67, "আল-মুলক", "الملك", "Al-Mulk", "সার্বভৌম কর্তৃত্ব", 30, "মক্কী"),
    (68, "আল-কলম", "القلم", "Al-Qalam", "কলম", 52, "মক্কী"),
    (69, "আল-হাক্কাহ", "الحاقة", "Al-Haqqah", "নিশ্চিত সত্য", 52, "মক্কী"),
    (70, "আল-মাআরিজ", "المعارج", "Al-Ma'arij", "উন্নয়নের সোপান", 44, "মক্কী"),
    (71, "নূহ", "نوح", "Nuh", "নবী নূহ", 28, "মক্কী"),
    (72, "আল-জিন", "الجن", "Al-Jinn", "জিন সম্প্রদায়", 28, "মক্কী"),
    (73, "আল-মুযযাম্মিল", "المزمل", "Al-Muzzammil", "বস্ত্রাচ্ছাদনকারী", 20, "মক্কী"),
    (74, "আল-মুদ্দাসসির", "المدثر", "Al-Muddaththir", "পোশাক পরিহিত", 56, "মক্কী"),
    (75, "আল-কিয়ামাহ", "القيامة", "Al-Qiyamah", "পুনরুত্থান", 40, "মক্কী"),
    (76, "আদ-দাহর", "الإنسان", "Al-Insan", "মানুষ", 31, "মাদানী"),
    (77, "আল-মুরসালাত", "المرسلات", "Al-Mursalat", "প্রেরিত বায়ু", 50, "মক্কী"),
    (78, "আন-নাবা", "النبأ", "An-Naba", "মহাসংবাদ", 40, "মক্কী"),
    (79, "আন-নাযিয়াত", "النازعات", "An-Nazi'at", "প্রচেষ্টাকারী", 46, "মক্কী"),
    (80, "আবাসা", "عبس", "Abasa", "ভ্রুকুটি", 42, "মক্কী"),
    (81, "আত-তাকভীর", "التكوير", "At-Takwir", "অন্ধকারাচ্ছন্ন", 29, "মক্কী"),
    (82, "আল-ইনফিতার", "الإنفطار", "Al-Infitar", "বিদীর্ণ করা", 19, "মক্কী"),
    (83, "আল-মুতাফফিফীন", "المطففين", "Al-Mutaffifin", "প্রতারণাকারী", 36, "মক্কী"),
    (84, "আল-ইনশিকাক", "الإنشقاق", "Al-Inshiqaq", "খণ্ডবিখণ্ডকরণ", 25, "মক্কী"),
    (85, "আল-বুরুজ", "البروج", "Al-Buruj", "নক্ষত্রপুঞ্জ", 22, "মক্কী"),
    (86, "আত-তারিক", "الطارق", "At-Tariq", "রাতের আগন্তুক", 17, "মক্কী"),
    (87, "আল-আলা", "الأعلى", "Al-A'la", "সর্বোন্নত", 19, "মক্কী"),
    (88, "আল-গাশিয়াহ", "الغاشية", "Al-Ghashiyah", "বিহ্বলকর ঘটনা", 26, "মক্কী"),
    (89, "আল-ফজর", "الفجر", "Al-Fajr", "ভোরবেলা", 30, "মক্কী"),
    (90, "আল-বালাদ", "البلد", "Al-Balad", "নগর", 20, "মক্কী"),
    (91, "আশ-শামস", "الشمس", "Ash-Shams", "সূর্য", 15, "মক্কী"),
    (92, "আল-লাইল", "الليل", "Al-Layl", "রাত্রি", 21, "মক্কী"),
    (93, "আদ-দুহা", "الضحى", "Ad-Duha", "পূর্বাহ্নের সূর্যকিরণ", 11, "মক্কী"),
    (94, "আল-ইনশিরাহ", "الشرح", "Ash-Sharh", "বক্ষ প্রশস্তকরণ", 8, "মক্কী"),
    (95, "আত-তীন", "التين", "At-Tin", "ডুমুর", 8, "মক্কী"),
    (96, "আল-আলাক", "العلق", "Al-Alaq", "রক্তপিণ্ড", 19, "মক্কী"),
    (97, "আল-কদর", "القدر", "Al-Qadr", "মহিমান্বিত", 5, "মক্কী"),
    (98, "আল-বাইয়্যিনাহ", "البينة", "Al-Bayyinah", "সুস্পষ্ট প্রমাণ", 8, "মাদানী"),
    (99, "আয-যিলযাল", "الزلزلة", "Az-Zalzalah", "ভূমিকম্প", 8, "মাদানী"),
    (100, "আল-আদিয়াত", "العاديات", "Al-Adiyat", "অভিযানকারী", 11, "মক্কী"),
    (101, "আল-কারিআহ", "القارعة", "Al-Qari'ah", "মহাসংকট", 11, "মক্কী"),
    (102, "আত-তাকাসুর", "التكاثر", "At-Takathur", "প্রাচুর্যের প্রতিযোগিতা", 8, "মক্কী"),
    (103, "আল-আসর", "العصر", "Al-Asr", "সময়", 3, "মক্কী"),
    (104, "আল-হুমাযাহ", "الهمزة", "Al-Humazah", "পরনিন্দাকারী", 9, "মক্কী"),
    (105, "আল-ফীল", "الفيل", "Al-Fil", "হাতি", 5, "মক্কী"),
    (106, "কুরাইশ", "قريش", "Quraysh", "কুরাইশ গোত্র", 4, "মক্কী"),
    (107, "আল-মাউন", "الماعون", "Al-Ma'un", "নিত্যপ্রয়োজনীয় জিনিস", 7, "মক্কী"),
    (108, "আল-কাওসার", "الكوثر", "Al-Kawthar", "প্রাচুর্য", 3, "মক্কী"),
    (109, "আল-কাফিরুন", "الكافرون", "Al-Kafirun", "অবিশ্বাসীগণ", 6, "মক্কী"),
    (110, "আন-নাসর", "النصر", "An-Nasr", "সাহায্য", 3, "মাদানী"),
    (111, "আল-লাহাব", "المسد", "Al-Masad", "জ্বলন্ত অঙ্গার", 5, "মক্কী"),
    (112, "আল-ইখলাস", "الإخلاص", "Al-Ikhlas", "একত্ববাদ", 4, "মক্কী"),
    (113, "আল-ফালাক", "الفلق", "Al-Falaq", "নিশিভোর", 5, "মক্কী"),
    (114, "আন-নাস", "الناس", "An-Nas", "মানবজাতি", 6, "মক্কী"),
]

RECITERS = [
    {"id": "ar.alafasy", "name_bn": "মিশারি রশিদ আল-আফাসি", "slug": "Alafasy_128kbps"},
    {"id": "ar.abdulbasitmurattal", "name_bn": "আবদুল বাসিত (মুরাত্তাল)", "slug": "Abdul_Basit_Murattal_64kbps"},
    {"id": "ar.husary", "name_bn": "মাহমুদ খলিল আল-হুসরি", "slug": "Husary_64kbps"},
    {"id": "ar.mahermuaiqly", "name_bn": "মাহের আল-মুয়াইকলি", "slug": "MaherAlMuaiqly128kbps"},
    {"id": "ar.saoodshuraym", "name_bn": "সাউদ আশ-শুরাইম", "slug": "Saood_ash-Shuraym_64kbps"},
]

TRANSLATIONS = [
    {"id": "bn.bengali", "name_bn": "মুহিউদ্দীন খান"},
    {"id": "bn.hoque", "name_bn": "জহুরুল হক"},
]

# Offline seed for frequently read Surahs so Quran opens instantly even offline
SEED_SURAHS: Dict[int, List[Dict[str, Any]]] = {
    1: [
        {"numberInSurah": 1, "ar": "بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ", "bn": "শুরু করছি আল্লাহর নামে যিনি পরম করুণাময়, অতি দয়ালু।"},
        {"numberInSurah": 2, "ar": "الْحَمْدُ لِلَّهِ رَبِّ الْعَالَمِينَ", "bn": "সমস্ত প্রশংসা আল্লাহর জন্য, যিনি সকল সৃষ্টির প্রতিপালক।"},
        {"numberInSurah": 3, "ar": "الرَّحْمَٰنِ الرَّحِيمِ", "bn": "যিনি পরম করুণাময়, অতি দয়ালু।"},
        {"numberInSurah": 4, "ar": "مَالِكِ يَوْمِ الدِّينِ", "bn": "যিনি বিচার দিনের মালিক।"},
        {"numberInSurah": 5, "ar": "إِيَّاكَ نَعْبُدُ وَإِيَّاكَ نَسْتَعِينُ", "bn": "আমরা একমাত্র তোমারই ইবাদত করি এবং একমাত্র তোমারই কাছে সাহায্য চাই।"},
        {"numberInSurah": 6, "ar": "اهْدِنَا الصِّرَاطَ الْمُسْتَقِيمَ", "bn": "আমাদেরকে সরল পথ দেখাও।"},
        {"numberInSurah": 7, "ar": "صِرَاطَ الَّذِينَ أَنْعَمْتَ عَلَيْهِمْ غَيْرِ الْمَغْضُوبِ عَلَيْهِمْ وَلَا الضَّالِّينَ", "bn": "সেসব লোকের পথ, যাদেরকে তুমি নিয়ামত দান করেছ; তাদের পথ নয়, যাদের প্রতি তোমার গজব নাজিল হয়েছে এবং যারা পথভ্রষ্ট হয়েছে।"},
    ],
    103: [
        {"numberInSurah": 1, "ar": "وَالْعَصْرِ", "bn": "কসম সময়ের।"},
        {"numberInSurah": 2, "ar": "إِنَّ الْإِنسَانَ لَفِي خُسْرٍ", "bn": "নিশ্চয় মানুষ ক্ষতিগ্রস্ত।"},
        {"numberInSurah": 3, "ar": "إِلَّا الَّذِينَ آمَنُوا وَعَمِلُوا الصَّالِحَاتِ وَتَوَاصَوْا بِالْحَقِّ وَتَوَاصَوْا بِالصَّبْرِ", "bn": "কিন্তু তারা নয়, যারা বিশ্বাস স্থাপন করে ও সৎকর্ম করে এবং পরস্পরকে সত্যের উপদেশ দেয় ও ধৈর্যের উপদেশ দেয়।"},
    ],
    108: [
        {"numberInSurah": 1, "ar": "إِنَّا أَعْطَيْنَاكَ الْكَوْثَرَ", "bn": "নিশ্চয় আমি আপনাকে কাওসার দান করেছি।"},
        {"numberInSurah": 2, "ar": "فَصَلِّ لِرَبِّكَ وَانْحَرْ", "bn": "অতএব আপনার পালনকর্তার উদ্দেশ্যে নামাজ পড়ুন এবং কোরবানি করুন।"},
        {"numberInSurah": 3, "ar": "إِنَّ شَانِئَكَ هُوَ الْأَبْتَرُ", "bn": "যে আপনার শত্রু, সেই তো লেজকাটা (নির্বংশ)।"},
    ],
    112: [
        {"numberInSurah": 1, "ar": "قُلْ هُوَ اللَّهُ أَحَدٌ", "bn": "বলুন, তিনি আল্লাহ, এক ও অদ্বিতীয়।"},
        {"numberInSurah": 2, "ar": "اللَّهُ الصَّمَدُ", "bn": "আল্লাহ অমুখাপেক্ষী।"},
        {"numberInSurah": 3, "ar": "لَمْ يَلِدْ وَلَمْ يُولَدْ", "bn": "তিনি কাউকে জন্ম দেননি এবং কেউ তাঁকে জন্ম দেয়নি।"},
        {"numberInSurah": 4, "ar": "وَلَمْ يَكُن لَّهُ كُفُوًا أَحَدٌ", "bn": "এবং তাঁর সমতুল্য কেউ নেই।"},
    ],
    113: [
        {"numberInSurah": 1, "ar": "قُلْ أَعُوذُ بِرَبِّ الْفَلَقِ", "bn": "বলুন, আমি আশ্রয় গ্রহণ করছি প্রভাতের পালনকর্তার।"},
        {"numberInSurah": 2, "ar": "مِن شَرِّ مَا خَلَقَ", "bn": "তিনি যা সৃষ্টি করেছেন, তার অনিষ্ট থেকে।"},
        {"numberInSurah": 3, "ar": "وَمِن شَرِّ غَاسِقٍ إِذَا وَقَبَ", "bn": "অন্ধকার রাত্রির অনিষ্ট থেকে, যখন তা সমাগত হয়।"},
        {"numberInSurah": 4, "ar": "وَمِن شَرِّ النَّفَّاثَاتِ فِي الْعُقَدِ", "bn": "গ্রন্থিতে ফুঁৎকার দিয়ে জাদুকারিনীদের অনিষ্ট থেকে।"},
        {"numberInSurah": 5, "ar": "وَمِن شَرِّ حَاسِدٍ إِذَا حَسَدَ", "bn": "এবং হিংসুকের অনিষ্ট থেকে, যখন সে হিংসা করে।"},
    ],
    114: [
        {"numberInSurah": 1, "ar": "قُلْ أَعُوذُ بِرَبِّ النَّاسِ", "bn": "বলুন, আমি আশ্রয় গ্রহণ করছি মানুষের পালনকর্তার।"},
        {"numberInSurah": 2, "ar": "مَلِكِ النَّاسِ", "bn": "মানুষের অধিপতির।"},
        {"numberInSurah": 3, "ar": "إِلَٰهِ النَّاسِ", "bn": "মানুষের মা'বুদের।"},
        {"numberInSurah": 4, "ar": "مِن شَرِّ الْوَسْوَاسِ الْخَنَّاسِ", "bn": "তার অনিষ্ট থেকে, যে কুমন্ত্রণা দেয় ও আত্মগোপন করে।"},
        {"numberInSurah": 5, "ar": "الَّذِي يُوَسْوِسُ فِي صُدُورِ النَّاسِ", "bn": "যে কুমন্ত্রণা দেয় মানুষের অন্তরে।"},
        {"numberInSurah": 6, "ar": "مِنَ الْجِنَّةِ وَالنَّاسِ", "bn": "জিনের মধ্য থেকে অথবা মানুষের মধ্য থেকে।"},
    ],
}

# Precomputed cumulative ayah offsets for global ayah number (for CDN audio)
_CUMULATIVE: Dict[int, int] = {}
_running = 0
for _item in SURAHS_RAW:
    _CUMULATIVE[_item[0]] = _running
    _running += _item[5]

SURAHS: List[Dict[str, Any]] = [
    {
        "number": n,
        "name_bn": bn,
        "name_ar": ar,
        "name_en": en,
        "meaning_bn": meaning,
        "ayahs": ayahs,
        "type_bn": typ,
    }
    for n, bn, ar, en, meaning, ayahs, typ in SURAHS_RAW
]


def get_surah_meta(number: int) -> Dict[str, Any]:
    for s in SURAHS:
        if s["number"] == number:
            return s
    return SURAHS[0]


def get_surah_audio_url(number: int, reciter_id: str = "ar.alafasy") -> str:
    """Return full Surah MP3 stream URL from Islamic Network CDN."""
    return f"https://cdn.islamic.network/quran/audio-surah/128/{reciter_id}/{number}.mp3"


def get_ayah_audio_url(surah_num: int, ayah_num: int, reciter_id: str = "ar.alafasy") -> str:
    """Return single Ayah MP3 stream URL using everyayah.com mirror."""
    slug = "Alafasy_128kbps"
    for r in RECITERS:
        if r["id"] == reciter_id:
            slug = r["slug"]
            break
    return f"https://everyayah.com/data/{slug}/{surah_num:03d}{ayah_num:03d}.mp3"


class QuranService:
    """Fetches and caches all 114 Surahs (Arabic + Bangla translation)."""

    def __init__(self, store: ConfigStore) -> None:
        self.store = store

    def list_surahs(self) -> List[Dict[str, Any]]:
        return SURAHS

    def get_surah(self, number: int, translation: Optional[str] = None, reciter: Optional[str] = None) -> Dict[str, Any]:
        cfg = self.store.get_config()
        trans_id = translation or str(cfg.get("quran_translation", "bn.bengali"))
        rec_id = reciter or str(cfg.get("quran_reciter", "ar.alafasy"))
        meta = get_surah_meta(int(number))
        num = int(meta["number"])
        cache_key = f"s{num}|{trans_id}"

        cached = self.store.get_cache("quran_cache", cache_key)
        if cached and cached.get("ayahs"):
            return {
                "meta": meta,
                "translation": trans_id,
                "reciter": rec_id,
                "source": "cache",
                "audio_url": get_surah_audio_url(num, rec_id),
                "ayahs": [
                    {**a, "audio_url": get_ayah_audio_url(num, a["numberInSurah"], rec_id)}
                    for a in cached["ayahs"]
                ],
            }

        # Fetch from AlQuran Cloud API
        url = f"https://api.alquran.cloud/v1/surah/{num}/editions/quran-uthmani,{trans_id}"
        req = urllib.request.Request(url, headers={"User-Agent": "IbadatDesktop/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=12) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            if data.get("code") == 200 and isinstance(data.get("data"), list) and len(data["data"]) >= 2:
                ar_ayahs = data["data"][0].get("ayahs", [])
                bn_ayahs = data["data"][1].get("ayahs", [])
                combined: List[Dict[str, Any]] = []
                for idx, ar_a in enumerate(ar_ayahs):
                    bn_text = bn_ayahs[idx].get("text", "") if idx < len(bn_ayahs) else ""
                    ar_text = ar_a.get("text", "")
                    # Strip leading Bismillah from first ayah for non-Fatihah/non-Tawbah Surahs
                    if num not in (1, 9) and ar_a.get("numberInSurah") == 1:
                        bismillah_prefix = "بِسْمِ ٱللَّهِ ٱلرَّحْمَٰنِ ٱلرَّحِيمِ"
                        if ar_text.startswith(bismillah_prefix):
                            ar_text = ar_text[len(bismillah_prefix):].strip()
                    combined.append(
                        {
                            "numberInSurah": int(ar_a.get("numberInSurah", idx + 1)),
                            "ar": ar_text,
                            "bn": bn_text,
                            "page": int(ar_a.get("page", 0)),
                            "juz": int(ar_a.get("juz", 0)),
                        }
                    )
                self.store.set_cache("quran_cache", cache_key, {"ayahs": combined})
                return {
                    "meta": meta,
                    "translation": trans_id,
                    "reciter": rec_id,
                    "source": "online",
                    "audio_url": get_surah_audio_url(num, rec_id),
                    "ayahs": [
                        {**a, "audio_url": get_ayah_audio_url(num, a["numberInSurah"], rec_id)}
                        for a in combined
                    ],
                }
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
            pass

        # Offline seed fallback for popular Surahs
        if num in SEED_SURAHS:
            return {
                "meta": meta,
                "translation": trans_id,
                "reciter": rec_id,
                "source": "offline_seed",
                "audio_url": get_surah_audio_url(num, rec_id),
                "ayahs": [
                    {**a, "audio_url": get_ayah_audio_url(num, a["numberInSurah"], rec_id)}
                    for a in SEED_SURAHS[num]
                ],
            }

        return {
            "meta": meta,
            "translation": trans_id,
            "reciter": rec_id,
            "source": "offline_unavailable",
            "error_bn": "এই সূরাটি এখনো অফলাইনে সংরক্ষিত নেই। অনুগ্রহ করে ইন্টারনেট সংযোগ চালু করে আবার চেষ্টা করুন।",
            "audio_url": get_surah_audio_url(num, rec_id),
            "ayahs": [],
        }
