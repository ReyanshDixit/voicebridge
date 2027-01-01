from dataclasses import dataclass
from typing import Protocol

from voicebridge.asr.language_id import LanguageDetection, LanguageIdentifier
from voicebridge.asr.tinyasr_engine import ASREngine
from voicebridge.translation.base import TranslationProvider


@dataclass
class PipelineResult:
    source_text: str
    source_language: str
    translated_text: str
    target_language: str
    translation_applied: bool
    language_fallback: bool = False


class Transcriber(Protocol):
    def transcribe(self, pcm: bytes, sample_rate: int) -> str: ...


class Pipeline:
    def __init__(
        self,
        asr: ASREngine,
        lid: LanguageIdentifier,
        translator: TranslationProvider | None,
    ) -> None:
        self.asr = asr
        self.lid = lid
        self.translator = translator

    def run(
        self,
        pcm: bytes,
        sample_rate: int,
        target_language: str,
        source_language_override: str | None = None,
    ) -> PipelineResult:
        if not pcm:
            return PipelineResult(
                source_text="",
                source_language=source_language_override or "en",
                translated_text="",
                target_language=target_language,
                translation_applied=False,
                language_fallback=source_language_override is None,
            )
        text = self.asr.transcribe(pcm, sample_rate)
        fallback = False
        if source_language_override:
            detected = source_language_override
        else:
            detected, fallback = self._detect_language(pcm, sample_rate)
        if detected == target_language or self.translator is None:
            return PipelineResult(
                source_text=text,
                source_language=detected,
                translated_text=text,
                target_language=target_language,
                translation_applied=False,
                language_fallback=fallback,
            )
        translated = self.translator.translate(text, detected, target_language)
        return PipelineResult(
            source_text=text,
            source_language=detected,
            translated_text=translated,
            target_language=target_language,
            translation_applied=True,
            language_fallback=fallback,
        )

    def _detect_language(self, pcm: bytes, sample_rate: int) -> tuple[str, bool]:
        result = self.lid.detect(pcm, sample_rate)
        if isinstance(result, LanguageDetection):
            return result.language, result.fallback
        return str(result), False
