import re

ARTIFACT_PATTERN = re.compile(
    r"<\s*(?:blank|unk|pad|s|/s|mask|sep|cls)\s*>|\[(?:blank|unk|pad)\]",
    re.IGNORECASE,
)


def normalize_source_text(text: str) -> str:
    return " ".join((text or "").split())


def has_translation_artifacts(text: str) -> bool:
    if text is None:
        return True
    stripped = text.strip()
    if not stripped:
        return True
    return ARTIFACT_PATTERN.search(stripped) is not None


def sanitize_translation(source_text: str, translated_text: str) -> str:
    if has_translation_artifacts(translated_text):
        return source_text
    return translated_text.strip()
