from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from dataclasses import dataclass, field
from typing import Protocol

from voicebridge.asr.language_id import LanguageDetection, LanguageIdentifier
from voicebridge.asr.tinyasr_engine import ASREngine
from voicebridge.languages import looks_like_hinglish, pick_allowed_language
from voicebridge.logging_setup import get_logger
from voicebridge.translation.base import TranslationProvider
from voicebridge.translation.quality import normalize_source_text, sanitize_translation

log = get_logger(__name__)

TRANSLATE_TIMEOUT_S = 20.0
ASR_TIMEOUT_S = 90.0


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
        translate_timeout_s: float = TRANSLATE_TIMEOUT_S,
        asr_timeout_s: float = ASR_TIMEOUT_S,
    ) -> None:
        self.asr = asr
        self.lid = lid
        self.translator = translator
        self.translate_timeout_s = translate_timeout_s
        self.asr_timeout_s = asr_timeout_s

    def warmup(self) -> None:
        for component, name in (
            (self.asr, "asr"),
            (self.lid, "lid"),
            (self.translator, "translator"),
        ):
            warmup = getattr(component, "warmup", None)
            if not callable(warmup):
                continue
            try:
                warmup()
            except Exception as exc:
                log.warning("pipeline_warmup_failed", component=name, error=str(exc))

    def apply_source_languages(
        self,
        source_languages: list[str] | tuple[str, ...] | None,
        source_language_override: str | None = None,
    ) -> None:
        allowed = () if source_language_override else tuple(source_languages or ())
        if hasattr(self.asr, "language"):
            self.asr.language = source_language_override
        if hasattr(self.asr, "allowed_languages"):
            self.asr.allowed_languages = allowed
        setter = getattr(self.lid, "set_allowed_languages", None)
        if callable(setter):
            setter(allowed)
        elif hasattr(self.lid, "allowed_languages"):
            self.lid.allowed_languages = allowed

    def run(
        self,
        pcm: bytes,
        sample_rate: int,
        target_language: str,
        source_language_override: str | None = None,
        source_text: str | None = None,
        detected_language: str | None = None,
        source_languages: list[str] | tuple[str, ...] | None = None,
    ) -> PipelineResult:
        import time

        timings: dict[str, float] = {}
        self.apply_source_languages(source_languages, source_language_override)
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
                text = self._safe_transcribe(pcm, sample_rate)
                detected = source_language_override
                timings["asr"] = time.perf_counter() - started
                timings["lid"] = 0.0
            elif detected_language:
                text = self._safe_transcribe(pcm, sample_rate)
                detected = detected_language
                if source_languages:
                    detected = pick_allowed_language(
                        detected_language,
                        source_languages,
                        detected_language,
                    )
                timings["asr"] = time.perf_counter() - started
                timings["lid"] = 0.0
            else:
                text, detected, fallback, asr_s, lid_s = self._transcribe_and_detect(
                    pcm, sample_rate, source_languages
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
                if source_languages:
                    detected = pick_allowed_language(
                        detected_language,
                        source_languages,
                        detected_language,
                    )
                timings["lid"] = 0.0
            else:
                started = time.perf_counter()
                detected, fallback = self._detect_language(pcm, sample_rate, source_languages)
                timings["lid"] = time.perf_counter() - started
        text = normalize_source_text(text)
        detected = self._refine_language(
            text,
            detected,
            source_language_override,
            source_languages,
        )
        if detected == target_language and not (
            target_language == "en" and looks_like_hinglish(text)
        ):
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
        translated, applied = self._translate(
            text,
            detected,
            target_language,
            pcm,
            sample_rate,
        )
        timings["translate"] = time.perf_counter() - started
        return PipelineResult(
            source_text=text,
            source_language=detected,
            translated_text=translated,
            target_language=target_language,
            translation_applied=applied,
            language_fallback=fallback,
            timings=timings,
        )

    def _refine_language(
        self,
        text: str,
        detected: str,
        source_language_override: str | None,
        source_languages: list[str] | tuple[str, ...] | None,
    ) -> str:
        if source_language_override:
            return source_language_override
        language = detected
        if looks_like_hinglish(text):
            language = "hi"
        if source_languages:
            language = pick_allowed_language(language, source_languages, language or "en")
        return language

    def _safe_transcribe(self, pcm: bytes, sample_rate: int) -> str:
        try:
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(self.asr.transcribe, pcm, sample_rate)
                return str(future.result(timeout=self.asr_timeout_s) or "")
        except FutureTimeout:
            log.error("pipeline_asr_timeout", timeout_s=self.asr_timeout_s)
            return ""
        except Exception as exc:
            log.error("pipeline_asr_failed", error=str(exc))
            return ""

    def _translate(
        self,
        text: str,
        detected: str,
        target_language: str,
        pcm: bytes,
        sample_rate: int,
    ) -> tuple[str, bool]:
        speech = self._speech_translate(pcm, sample_rate, detected, target_language)
        if speech:
            return sanitize_translation(text, speech), True
        if self.translator is None:
            return text, False
        try:
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(
                    self.translator.translate,
                    text,
                    detected,
                    target_language,
                )
                translated = future.result(timeout=self.translate_timeout_s)
        except FutureTimeout:
            log.error(
                "pipeline_translate_timeout",
                timeout_s=self.translate_timeout_s,
                source=detected,
                target=target_language,
            )
            return text, False
        except Exception as exc:
            log.error("pipeline_translate_failed", error=str(exc))
            return text, False
        return sanitize_translation(text, translated), True

    def _speech_translate(
        self,
        pcm: bytes,
        sample_rate: int,
        detected: str,
        target_language: str,
    ) -> str:
        if target_language != "en" or not pcm or detected == "en":
            return ""
        translator = getattr(self.asr, "translate_to_english", None)
        if not callable(translator):
            return ""
        try:
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(translator, pcm, sample_rate, detected)
                return str(future.result(timeout=self.asr_timeout_s) or "")
        except FutureTimeout:
            log.error("pipeline_speech_translate_timeout", timeout_s=self.asr_timeout_s)
            return ""
        except Exception as exc:
            log.warning("pipeline_speech_translate_failed", error=str(exc))
            return ""

    def _transcribe_and_detect(
        self,
        pcm: bytes,
        sample_rate: int,
        source_languages: list[str] | tuple[str, ...] | None,
    ) -> tuple[str, str, bool, float, float]:
        import time

        asr_language = getattr(self.asr, "last_language", None)
        override = getattr(self.asr, "language", None)
        whisper_asr = callable(getattr(self.asr, "detect_language", None))
        if override:
            started = time.perf_counter()
            text = self._safe_transcribe(pcm, sample_rate)
            return text, str(override), False, time.perf_counter() - started, 0.0
        if whisper_asr or (asr_language and not source_languages):
            started = time.perf_counter()
            text = self._safe_transcribe(pcm, sample_rate)
            asr_s = time.perf_counter() - started
            stream_language = getattr(self.asr, "last_language", None) or asr_language
            if stream_language:
                chosen = str(stream_language)
                if source_languages:
                    chosen = pick_allowed_language(chosen, source_languages, chosen)
                return text, chosen, False, asr_s, 0.0
            lid_started = time.perf_counter()
            detected, fallback = self._detect_language(pcm, sample_rate, source_languages)
            return text, detected, fallback, asr_s, time.perf_counter() - lid_started

        def _asr() -> tuple[str, float]:
            started = time.perf_counter()
            return self._safe_transcribe(pcm, sample_rate), time.perf_counter() - started

        def _lid() -> tuple[str, bool, float]:
            started = time.perf_counter()
            language, fallback = self._detect_language(pcm, sample_rate, source_languages)
            return language, fallback, time.perf_counter() - started

        with ThreadPoolExecutor(max_workers=2) as pool:
            asr_future = pool.submit(_asr)
            lid_future = pool.submit(_lid)
            text, asr_s = asr_future.result()
            detected, fallback, lid_s = lid_future.result()
        stream_language = getattr(self.asr, "last_language", None)
        if stream_language:
            chosen = str(stream_language)
            if source_languages:
                chosen = pick_allowed_language(chosen, source_languages, detected)
            return text, chosen, False, asr_s, lid_s
        return text, detected, fallback, asr_s, lid_s

    def _detect_language(
        self,
        pcm: bytes,
        sample_rate: int,
        source_languages: list[str] | tuple[str, ...] | None = None,
    ) -> tuple[str, bool]:
        try:
            result = self.lid.detect(pcm, sample_rate)
        except Exception as exc:
            log.warning("pipeline_lid_failed", error=str(exc))
            fallback_language = pick_allowed_language(None, source_languages, "en")
            return fallback_language, True
        if isinstance(result, LanguageDetection):
            language, used_fallback = result.language, result.fallback
        else:
            language, used_fallback = str(result), False
        if source_languages:
            language = pick_allowed_language(language, source_languages, language)
        return language, used_fallback
