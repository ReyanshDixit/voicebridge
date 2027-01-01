from dataclasses import dataclass
from typing import Protocol

from voicebridge.asr.language_id import LanguageIdentifier
from voicebridge.asr.tinyasr_engine import ASREngine
from voicebridge.logging_setup import get_logger
from voicebridge.translation.base import TranslationProvider

log = get_logger(__name__)


@dataclass
class PipelineResult:
    source_text: str
    source_language: str
    translated_text: str
    target_language: str
    translation_applied: bool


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
        text = self.asr.transcribe(pcm, sample_rate)
        detected = source_language_override or self.lid.detect(pcm, sample_rate)
        if detected == target_language or self.translator is None:
            return PipelineResult(
                source_text=text,
                source_language=detected,
                translated_text=text,
                target_language=target_language,
                translation_applied=False,
            )
        try:
            translated = self.translator.translate(text, detected, target_language)
        except Exception as exc:
            log.warning("translation_skipped", error=str(exc))
            return PipelineResult(
                source_text=text,
                source_language=detected,
                translated_text=text,
                target_language=target_language,
                translation_applied=False,
            )
        return PipelineResult(
            source_text=text,
            source_language=detected,
            translated_text=translated,
            target_language=target_language,
            translation_applied=True,
        )
