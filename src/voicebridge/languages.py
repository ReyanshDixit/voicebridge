from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Language:
    code: str
    name: str
    native_name: str


WHISPER_LANGUAGES: tuple[Language, ...] = (
    Language("af", "Afrikaans", "Afrikaans"),
    Language("am", "Amharic", "አማርኛ"),
    Language("ar", "Arabic", "العربية"),
    Language("as", "Assamese", "অসমীয়া"),
    Language("az", "Azerbaijani", "Azərbaycan"),
    Language("ba", "Bashkir", "Башҡорт"),
    Language("be", "Belarusian", "Беларуская"),
    Language("bg", "Bulgarian", "Български"),
    Language("bn", "Bengali", "বাংলা"),
    Language("bo", "Tibetan", "བོད་ཡིག"),
    Language("br", "Breton", "Brezhoneg"),
    Language("bs", "Bosnian", "Bosanski"),
    Language("ca", "Catalan", "Català"),
    Language("cs", "Czech", "Čeština"),
    Language("cy", "Welsh", "Cymraeg"),
    Language("da", "Danish", "Dansk"),
    Language("de", "German", "Deutsch"),
    Language("el", "Greek", "Ελληνικά"),
    Language("en", "English", "English"),
    Language("es", "Spanish", "Español"),
    Language("et", "Estonian", "Eesti"),
    Language("eu", "Basque", "Euskara"),
    Language("fa", "Persian", "فارسی"),
    Language("fi", "Finnish", "Suomi"),
    Language("fo", "Faroese", "Føroyskt"),
    Language("fr", "French", "Français"),
    Language("gl", "Galician", "Galego"),
    Language("gu", "Gujarati", "ગુજરાતી"),
    Language("ha", "Hausa", "Hausa"),
    Language("haw", "Hawaiian", "ʻŌlelo Hawaiʻi"),
    Language("he", "Hebrew", "עברית"),
    Language("hi", "Hindi", "हिन्दी"),
    Language("hr", "Croatian", "Hrvatski"),
    Language("ht", "Haitian Creole", "Kreyòl ayisyen"),
    Language("hu", "Hungarian", "Magyar"),
    Language("hy", "Armenian", "Հայերեն"),
    Language("id", "Indonesian", "Bahasa Indonesia"),
    Language("is", "Icelandic", "Íslenska"),
    Language("it", "Italian", "Italiano"),
    Language("ja", "Japanese", "日本語"),
    Language("jw", "Javanese", "Basa Jawa"),
    Language("ka", "Georgian", "ქართული"),
    Language("kk", "Kazakh", "Қазақ"),
    Language("km", "Khmer", "ខ្មែរ"),
    Language("kn", "Kannada", "ಕನ್ನಡ"),
    Language("ko", "Korean", "한국어"),
    Language("la", "Latin", "Latina"),
    Language("lb", "Luxembourgish", "Lëtzebuergesch"),
    Language("ln", "Lingala", "Lingála"),
    Language("lo", "Lao", "ລາວ"),
    Language("lt", "Lithuanian", "Lietuvių"),
    Language("lv", "Latvian", "Latviešu"),
    Language("mg", "Malagasy", "Malagasy"),
    Language("mi", "Maori", "Māori"),
    Language("mk", "Macedonian", "Македонски"),
    Language("ml", "Malayalam", "മലയാളം"),
    Language("mn", "Mongolian", "Монгол"),
    Language("mr", "Marathi", "मराठी"),
    Language("ms", "Malay", "Bahasa Melayu"),
    Language("mt", "Maltese", "Malti"),
    Language("my", "Myanmar", "မြန်မာ"),
    Language("ne", "Nepali", "नेपाली"),
    Language("nl", "Dutch", "Nederlands"),
    Language("nn", "Norwegian Nynorsk", "Nynorsk"),
    Language("no", "Norwegian", "Norsk"),
    Language("oc", "Occitan", "Occitan"),
    Language("pa", "Punjabi", "ਪੰਜਾਬੀ"),
    Language("pl", "Polish", "Polski"),
    Language("ps", "Pashto", "پښتو"),
    Language("pt", "Portuguese", "Português"),
    Language("ro", "Romanian", "Română"),
    Language("ru", "Russian", "Русский"),
    Language("sa", "Sanskrit", "संस्कृतम्"),
    Language("sd", "Sindhi", "سنڌي"),
    Language("si", "Sinhala", "සිංහල"),
    Language("sk", "Slovak", "Slovenčina"),
    Language("sl", "Slovenian", "Slovenščina"),
    Language("sn", "Shona", "ChiShona"),
    Language("so", "Somali", "Soomaali"),
    Language("sq", "Albanian", "Shqip"),
    Language("sr", "Serbian", "Српски"),
    Language("su", "Sundanese", "Basa Sunda"),
    Language("sv", "Swedish", "Svenska"),
    Language("sw", "Swahili", "Kiswahili"),
    Language("ta", "Tamil", "தமிழ்"),
    Language("te", "Telugu", "తెలుగు"),
    Language("tg", "Tajik", "Тоҷикӣ"),
    Language("th", "Thai", "ไทย"),
    Language("tk", "Turkmen", "Türkmen"),
    Language("tl", "Tagalog", "Tagalog"),
    Language("tr", "Turkish", "Türkçe"),
    Language("tt", "Tatar", "Татар"),
    Language("uk", "Ukrainian", "Українська"),
    Language("ur", "Urdu", "اردو"),
    Language("uz", "Uzbek", "Oʻzbek"),
    Language("vi", "Vietnamese", "Tiếng Việt"),
    Language("yi", "Yiddish", "ייִדיש"),
    Language("yo", "Yoruba", "Yorùbá"),
    Language("zh", "Chinese", "中文"),
)

TINYASR_LANGUAGES: tuple[str, ...] = ("en", "es", "it", "pt")
TINYLID_LANGUAGES: tuple[str, ...] = ("en", "es", "it", "pt")
WHISPER_LANGUAGE_CODES: tuple[str, ...] = tuple(item.code for item in WHISPER_LANGUAGES)

ARGOS_LANGUAGES: tuple[Language, ...] = (
    Language("ar", "Arabic", "العربية"),
    Language("az", "Azerbaijani", "Azərbaycan"),
    Language("bg", "Bulgarian", "Български"),
    Language("bn", "Bengali", "বাংলা"),
    Language("ca", "Catalan", "Català"),
    Language("cs", "Czech", "Čeština"),
    Language("da", "Danish", "Dansk"),
    Language("de", "German", "Deutsch"),
    Language("el", "Greek", "Ελληνικά"),
    Language("en", "English", "English"),
    Language("eo", "Esperanto", "Esperanto"),
    Language("es", "Spanish", "Español"),
    Language("et", "Estonian", "Eesti"),
    Language("eu", "Basque", "Euskara"),
    Language("fa", "Persian", "فارسی"),
    Language("fi", "Finnish", "Suomi"),
    Language("fr", "French", "Français"),
    Language("ga", "Irish", "Gaeilge"),
    Language("gl", "Galician", "Galego"),
    Language("he", "Hebrew", "עברית"),
    Language("hi", "Hindi", "हिन्दी"),
    Language("hu", "Hungarian", "Magyar"),
    Language("id", "Indonesian", "Bahasa Indonesia"),
    Language("it", "Italian", "Italiano"),
    Language("ja", "Japanese", "日本語"),
    Language("ko", "Korean", "한국어"),
    Language("ky", "Kyrgyz", "Кыргызча"),
    Language("lt", "Lithuanian", "Lietuvių"),
    Language("lv", "Latvian", "Latviešu"),
    Language("ms", "Malay", "Bahasa Melayu"),
    Language("nb", "Norwegian Bokmål", "Norsk bokmål"),
    Language("nl", "Dutch", "Nederlands"),
    Language("pb", "Portuguese (Brazil)", "Português (Brasil)"),
    Language("pl", "Polish", "Polski"),
    Language("pt", "Portuguese", "Português"),
    Language("ro", "Romanian", "Română"),
    Language("ru", "Russian", "Русский"),
    Language("sk", "Slovak", "Slovenčina"),
    Language("sl", "Slovenian", "Slovenščina"),
    Language("sq", "Albanian", "Shqip"),
    Language("sv", "Swedish", "Svenska"),
    Language("sw", "Swahili", "Kiswahili"),
    Language("th", "Thai", "ไทย"),
    Language("tl", "Tagalog", "Tagalog"),
    Language("tr", "Turkish", "Türkçe"),
    Language("uk", "Ukrainian", "Українська"),
    Language("ur", "Urdu", "اردو"),
    Language("vi", "Vietnamese", "Tiếng Việt"),
    Language("zh", "Chinese", "中文"),
    Language("zt", "Chinese (Traditional)", "繁體中文"),
)

ARGOS_LANGUAGE_CODES: tuple[str, ...] = tuple(item.code for item in ARGOS_LANGUAGES)
OUTPUT_LANGUAGE_CODES: tuple[str, ...] = ARGOS_LANGUAGE_CODES
DEFAULT_FAVORITES: tuple[str, ...] = ("en", "hi", "es", "fr", "de")

_LANGUAGE_BY_CODE: dict[str, Language] = {}
for _item in WHISPER_LANGUAGES + ARGOS_LANGUAGES:
    _LANGUAGE_BY_CODE.setdefault(_item.code, _item)


def language_name(code: str) -> str:
    item = _LANGUAGE_BY_CODE.get(code)
    if item is None:
        return code
    return item.name


def language_label(code: str) -> str:
    item = _LANGUAGE_BY_CODE.get(code)
    if item is None:
        return code
    if item.native_name and item.native_name != item.name:
        return f"{item.name} ({item.native_name})"
    return item.name


def is_known_output_language(code: str) -> bool:
    return code in ARGOS_LANGUAGE_CODES


def is_known_source_language(code: str) -> bool:
    return code in WHISPER_LANGUAGE_CODES or code in ARGOS_LANGUAGE_CODES


def normalize_favorites(codes: list[str] | tuple[str, ...]) -> list[str]:
    seen: list[str] = []
    for code in codes:
        value = str(code).strip().lower()
        if not value or value in seen:
            continue
        if value not in ARGOS_LANGUAGE_CODES:
            continue
        seen.append(value)
    if not seen:
        return list(DEFAULT_FAVORITES)
    return seen


def asr_languages(backend: str) -> tuple[str, ...]:
    if backend == "tinyasr":
        return TINYASR_LANGUAGES
    if backend == "whisper":
        return WHISPER_LANGUAGE_CODES
    return WHISPER_LANGUAGE_CODES


def lid_languages(backend: str) -> tuple[str, ...]:
    if backend == "tinyasr":
        return TINYLID_LANGUAGES
    if backend == "whisper":
        return WHISPER_LANGUAGE_CODES
    return WHISPER_LANGUAGE_CODES


def normalize_language_codes(codes: list[str] | tuple[str, ...] | None) -> tuple[str, ...]:
    cleaned: list[str] = []
    for item in codes or ():
        code = str(item).strip().lower()
        if not code or code in {"auto", "detect"}:
            continue
        if code not in cleaned:
            cleaned.append(code)
    return tuple(cleaned)


def intersect_languages(
    allowed: list[str] | tuple[str, ...] | None,
    supported: tuple[str, ...],
) -> tuple[str, ...]:
    selected = normalize_language_codes(allowed)
    if not selected:
        return ()
    supported_set = set(supported)
    return tuple(code for code in selected if code in supported_set)


MIN_SWITCH_CONFIDENCE = 0.15


def pick_allowed_language(
    detected: str | None,
    allowed: list[str] | tuple[str, ...] | None,
    fallback: str,
    probabilities: list[tuple[str, float]] | tuple[tuple[str, float], ...] | None = None,
    min_confidence: float = MIN_SWITCH_CONFIDENCE,
) -> str:
    selected = normalize_language_codes(allowed)
    detected_code = (detected or "").strip().lower() or None
    if not selected:
        return detected_code or fallback
    if detected_code and detected_code in selected:
        return detected_code
    if probabilities:
        ranked = [
            (str(code).strip().lower(), float(score))
            for code, score in probabilities
            if str(code).strip().lower() in selected
        ]
        if ranked:
            ranked.sort(key=lambda item: item[1], reverse=True)
            candidate, score = ranked[0]
            if score >= min_confidence:
                return candidate
    fallback_code = (fallback or "").strip().lower()
    if fallback_code in selected:
        return fallback_code
    return selected[0]


HINGLISH_MARKERS: tuple[str, ...] = (
    "mera",
    "meri",
    "naam",
    "hai",
    "hain",
    "kya",
    "nahi",
    "nahin",
    "aap",
    "tum",
    "main",
    "mein",
    "hoon",
    "hun",
    "kaise",
    "bahut",
    "acha",
    "accha",
    "theek",
    "namaste",
    "namaskar",
)


DEVANAGARI_RE = re.compile("[\u0900-\u097f]")
_HINGLISH_RE = re.compile(
    r"(?<!\w)(?:" + "|".join(re.escape(marker) for marker in HINGLISH_MARKERS) + r")(?!\w)",
    re.IGNORECASE,
)


def contains_devanagari(text: str) -> bool:
    return bool(text) and DEVANAGARI_RE.search(text) is not None


def looks_like_hinglish(text: str) -> bool:
    if not text or contains_devanagari(text):
        return False
    return len(_HINGLISH_RE.findall(text)) >= 2


def fast_text_language(text: str | None, target_language: str) -> tuple[str, str] | None:
    """Return (language_code, reason) when text alone is enough to skip model LID."""
    cleaned = (text or "").strip()
    if not cleaned:
        return None
    if contains_devanagari(cleaned):
        return "hi", "devanagari"
    if looks_like_hinglish(cleaned):
        return "hi", "hinglish"
    if cleaned.isascii() and target_language == "en":
        return "en", "ascii_target_en"
    return None
