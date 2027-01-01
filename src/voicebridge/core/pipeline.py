from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Protocol

from voicebridge.asr.language_id import LanguageDetection, LanguageIdentifier
from voicebridge.asr.tinyasr_engine import ASREngine
from voicebridge.translation.base import TranslationProvider
from voicebridge.translation.quality import normalize_source_text, sanitize_translation


@dataclass
class PipelineResult:
    source_text: str
    source_language: str
    translated_text: str
    target_language: str
    translation_applied: bool
    language_fallback: bool = False
    timings: dict[str, float] = field(default_factory=dict)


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

    def warmup(self) -> None:
        warmup_asr = getattr(self.asr, "warmup", None)
        if callable(warmup_asr):
            warmup_asr()
        warmup_lid = getattr(self.lid, "warmup", None)
        if callable(warmup_lid):
            warmup_lid()
        warmup_translator = getattr(self.translator, "warmup", None)
        if callable(warmup_translator):
            warmup_translator()

    def run(
        self,
        pcm: bytes,
        sample_rate: int,
        target_language: str,
        source_language_override: str | None = None,
        source_text: str | None = None,
        detected_language: str | None = None,
    ) -> PipelineResult:
        import time

        timings: dict[str, float] = {}
        if not pcm and not source_text:
            return PipelineResult(
                source_text="",
                source_language=source_language_override or "en",
                translated_text="",
                target_language=target_language,
                translation_applied=False,
                language_fallback=source_language_override is None,
                timings=timings,
            )
        fallback = False
        if source_text is None:
            started = time.perf_counter()
            if source_language_override:
                text = self.asr.transcribe(pcm, sample_rate)
                detected = source_language_override
                timings["asr"] = time.perf_counter() - started
                timings["lid"] = 0.0
            elif detected_language:
                text = self.asr.transcribe(pcm, sample_rate)
                detected = detected_language
                timings["asr"] = time.perf_counter() - started
                timings["lid"] = 0.0
            else:
                text, detected, fallback, asr_s, lid_s = self._transcribe_and_detect(
                    pcm, sample_rate
                )
                timings["asr"] = asr_s
                timings["lid"] = lid_s
        else:
            text = source_text
            timings["asr"] = 0.0
            if source_language_override:
                detected = source_language_override
                timings["lid"] = 0.0
            elif detected_language:
                detected = detected_language
                timings["lid"] = 0.0
            else:
                started = time.perf_counter()
                detected, fallback = self._detect_language(pcm, sample_rate)
                timings["lid"] = time.perf_counter() - started
        text = normalize_source_text(text)
        if detected == target_language or self.translator is None:
            return PipelineResult(
                source_text=text,
                source_language=detected,
                translated_text=text,
                target_language=target_language,
                translation_applied=False,
                language_fallback=fallback,
                timings=timings,
            )
        started = time.perf_counter()
        translated = self.translator.translate(text, detected, target_language)
        translated = sanitize_translation(text, translated)
        timings["translate"] = time.perf_counter() - started
        return PipelineResult(
            source_text=text,
            source_language=detected,
            translated_text=translated,
            target_language=target_language,
            translation_applied=True,
            language_fallback=fallback,
            timings=timings,
        )

    def _transcribe_and_detect(
        self, pcm: bytes, sample_rate: int
    ) -> tuple[str, str, bool, float, float]:
        import time

        asr_language = getattr(self.asr, "last_language", None)
        if asr_language:
            started = time.perf_counter()
            text = self.asr.transcribe(pcm, sample_rate)
            return text, str(asr_language), False, time.perf_counter() - started, 0.0

        def _asr() -> tuple[str, float]:
            started = time.perf_counter()
            return self.asr.transcribe(pcm, sample_rate), time.perf_counter() - started

        def _lid() -> tuple[str, bool, float]:
            started = time.perf_counter()
            language, fallback = self._detect_language(pcm, sample_rate)
            return language, fallback, time.perf_counter() - started

        with ThreadPoolExecutor(max_workers=2) as pool:
            asr_future = pool.submit(_asr)
            lid_future = pool.submit(_lid)
            text, asr_s = asr_future.result()
            detected, fallback, lid_s = lid_future.result()
        stream_language = getattr(self.asr, "last_language", None)
        if stream_language:
            return text, str(stream_language), False, asr_s, lid_s
        return text, detected, fallback, asr_s, lid_s

    def _detect_language(self, pcm: bytes, sample_rate: int) -> tuple[str, bool]:
        result = self.lid.detect(pcm, sample_rate)
        if isinstance(result, LanguageDetection):
            return result.language, result.fallback
        return str(result), False
