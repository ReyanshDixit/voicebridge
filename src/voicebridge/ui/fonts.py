import subprocess
from functools import lru_cache

LANGUAGE_FONT_FALLBACKS: dict[str, tuple[str, ...]] = {
    "hi": ("Noto Sans Devanagari", "Noto Serif Devanagari", "FreeSans"),
    "mr": ("Noto Sans Devanagari", "Noto Serif Devanagari", "FreeSans"),
    "ne": ("Noto Sans Devanagari", "Noto Serif Devanagari", "FreeSans"),
    "bn": ("Noto Sans Bengali", "Noto Serif Bengali", "FreeSans"),
    "ta": ("Noto Sans Tamil", "Noto Serif Tamil", "FreeSans"),
    "te": ("Noto Sans Telugu", "Noto Serif Telugu", "FreeSans"),
    "kn": ("Noto Sans Kannada", "Noto Serif Kannada", "FreeSans"),
    "ml": ("Noto Sans Malayalam", "Noto Serif Malayalam", "FreeSans"),
    "gu": ("Noto Sans Gujarati", "Noto Serif Gujarati", "FreeSans"),
    "pa": ("Noto Sans Gurmukhi", "Noto Serif Gurmukhi", "FreeSans"),
    "ar": ("Noto Sans Arabic", "Noto Naskh Arabic", "FreeSans"),
    "he": ("Noto Sans Hebrew", "FreeSans"),
    "zh": ("Noto Sans CJK SC", "Noto Sans SC", "WenQuanYi Micro Hei"),
    "ja": ("Noto Sans CJK JP", "Noto Sans JP", "TakaoGothic"),
    "ko": ("Noto Sans CJK KR", "Noto Sans KR", "UnDotum"),
    "ru": ("Noto Sans", "DejaVu Sans", "FreeSans"),
    "en": ("Noto Sans", "DejaVu Sans", "FreeSans"),
}

DEFAULT_FONTS = ("Noto Sans", "DejaVu Sans", "FreeSans", "TkDefaultFont")


@lru_cache(maxsize=32)
def fontconfig_families(language: str) -> tuple[str, ...]:
    try:
        output = subprocess.check_output(
            ["fc-list", f":lang={language}", "family"],
            timeout=1.5,
            stderr=subprocess.DEVNULL,
            text=True,
        )
    except Exception:
        return ()
    families: list[str] = []
    for line in output.splitlines():
        family = line.split(",")[0].strip()
        if family and family not in families:
            families.append(family)
    return tuple(families)


def candidate_fonts(language: str) -> tuple[str, ...]:
    ordered: list[str] = []
    for family in fontconfig_families(language):
        if family not in ordered:
            ordered.append(family)
    for family in LANGUAGE_FONT_FALLBACKS.get(language, ()):
        if family not in ordered:
            ordered.append(family)
    for family in DEFAULT_FONTS:
        if family not in ordered:
            ordered.append(family)
    return tuple(ordered)


def pick_font_family(language: str, available: set[str] | None = None) -> str:
    candidates = candidate_fonts(language)
    if available is None:
        return candidates[0]
    lowered = {name.lower(): name for name in available}
    for family in candidates:
        match = lowered.get(family.lower())
        if match:
            return match
    return candidates[0]


def apply_script_font(widget, language: str, size: int = 12) -> str:
    available: set[str] | None = None
    try:
        available = set(widget.tk.call("font", "families"))
    except Exception:
        available = None
    family = pick_font_family(language, available)
    try:
        widget.configure(font=(family, size))
    except Exception:
        widget.configure(font=("TkDefaultFont", size))
        family = "TkDefaultFont"
    return family
