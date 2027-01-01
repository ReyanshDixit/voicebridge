from pathlib import Path

from voicebridge.asr.tinyasr_engine import ASREngine
from voicebridge.asr.whisper_engine import WhisperEngine, whisper_available
from voicebridge.languages import TINYASR_LANGUAGES, normalize_language_codes


def resolve_asr_backend(
    requested: str,
    source_language: str | None = None,
    source_languages: list[str] | tuple[str, ...] | None = None,
) -> str:
    backend = (requested or "auto").strip().lower()
    if backend == "whisper":
        return "whisper" if whisper_available() else "tinyasr"
    if backend == "tinyasr":
        return "tinyasr"
    candidates = []
    if source_language:
        candidates.append(source_language)
    candidates.extend(normalize_language_codes(source_languages))
    if any(code not in TINYASR_LANGUAGES for code in candidates) and whisper_available():
        return "whisper"
    if whisper_available():
        return "whisper"
    return "tinyasr"


def create_asr_engine(
    backend: str = "auto",
    model_path: Path | None = None,
    language: str | None = None,
    source_languages: list[str] | tuple[str, ...] | None = None,
):
    allowed = () if language else normalize_language_codes(source_languages)
    resolved = resolve_asr_backend(backend, language, allowed)
    if resolved == "whisper":
        return WhisperEngine(
            model_path=model_path,
            language=language,
            allowed_languages=allowed,
        )
    return ASREngine(
        model_path=model_path,
        language=language,
        allowed_languages=allowed,
    )
