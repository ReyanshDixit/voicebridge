from pathlib import Path

from voicebridge.asr.tinyasr_engine import ASREngine
from voicebridge.asr.whisper_engine import WhisperEngine, whisper_available
from voicebridge.languages import TINYASR_LANGUAGES


def resolve_asr_backend(requested: str, source_language: str | None = None) -> str:
    backend = (requested or "auto").strip().lower()
    if backend == "whisper":
        return "whisper" if whisper_available() else "tinyasr"
    if backend == "tinyasr":
        return "tinyasr"
    if source_language and source_language not in TINYASR_LANGUAGES and whisper_available():
        return "whisper"
    if whisper_available():
        return "whisper"
    return "tinyasr"


def create_asr_engine(
    backend: str = "auto",
    model_path: Path | None = None,
    language: str | None = None,
):
    resolved = resolve_asr_backend(backend, language)
    if resolved == "whisper":
        return WhisperEngine(model_path=model_path, language=language)
    return ASREngine(model_path=model_path, language=language)
