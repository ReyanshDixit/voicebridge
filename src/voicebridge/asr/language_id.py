from dataclasses import dataclass
from typing import Any

import numpy as np

from voicebridge.asr.tinyasr_engine import ASRError, _import_tinyasr, _offline_requested
from voicebridge.languages import TINYLID_LANGUAGES, intersect_languages, pick_allowed_language
from voicebridge.logging_setup import get_logger

log = get_logger(__name__)


@dataclass(frozen=True)
class LanguageDetection:
    language: str
    fallback: bool
    reason: str = ""
    confidence: float | None = None


class LanguageIdentifier:
    def __init__(
        self,
        fallback_language: str = "en",
        backend: str = "tinyasr",
        allowed_languages: tuple[str, ...] | list[str] | None = None,
        offline: bool | None = None,
    ) -> None:
        self.fallback_language = fallback_language
        self.backend = backend
        self.allowed_languages = tuple(allowed_languages or ())
        self.offline = _offline_requested() if offline is None else bool(offline)
        self._model = None
        self._unavailable = False
        self._whisper: Any = None
        self._last_probs: list[tuple[str, float]] = []

    def set_allowed_languages(self, languages: tuple[str, ...] | list[str] | None) -> None:
        self.allowed_languages = tuple(languages or ())
        if self._whisper is not None:
            self._whisper.allowed_languages = self.allowed_languages

    def _ensure(self) -> None:
        if self.backend == "whisper":
            if self._whisper is not None or self._unavailable:
                return
            try:
                from voicebridge.asr.whisper_engine import WhisperEngine

                self._whisper = WhisperEngine(allowed_languages=self.allowed_languages)
                self._whisper.warmup()
                log.info("language_id_model_loaded", backend="whisper")
            except Exception as exc:
                log.warning("language_id_unavailable", error=str(exc), backend="whisper")
                self._unavailable = True
            return
        if self._model is not None or self._unavailable:
            return
        try:
            mod = _import_tinyasr()
            if hasattr(mod, "Model"):
                try:
                    self._model = mod.Model("en-es-it-pt", offline=self.offline)
                except TypeError:
                    self._model = mod.Model("en-es-it-pt")
            elif hasattr(mod, "TinyLID"):
                self._model = mod.TinyLID()
            else:
                log.warning("language_id_unavailable", reason="no_lid_api")
                self._unavailable = True
                return
            log.info("language_id_model_loaded", backend="tinyasr", offline=self.offline)
        except (ASRError, Exception) as exc:
            log.warning("language_id_unavailable", error=str(exc), backend="tinyasr")
            self._unavailable = True
            self._model = None

    def warmup(self) -> None:
        try:
            self._ensure()
            if self._whisper is not None:
                self._whisper.warmup()
        except Exception as exc:
            log.warning("language_id_warmup_failed", error=str(exc))
            self._unavailable = True

    def detect(self, pcm: bytes, sample_rate: int) -> LanguageDetection:
        try:
            return self._detect(pcm, sample_rate)
        except Exception as exc:
            log.warning("language_id_error", error=str(exc))
            return self._fallback("error")

    def _detect(self, pcm: bytes, sample_rate: int) -> LanguageDetection:
        self._ensure()
        whisper_ready = self.backend == "whisper" and self._whisper is not None
        if self._model is None and not whisper_ready:
            log.warning(
                "language_id_fallback",
                reason="tinylid_unavailable",
                language=self._fallback_language(),
            )
            return self._fallback("tinylid_unavailable")
        if not pcm:
            log.warning(
                "language_id_fallback",
                reason="empty_audio",
                language=self._fallback_language(),
            )
            return self._fallback("empty_audio")
        language = None
        try:
            if self.backend == "whisper":
                language = self._detect_with_whisper(pcm, sample_rate)
            else:
                language = self._detect_with_model(pcm, sample_rate)
        except Exception as exc:
            log.warning("language_id_error", error=str(exc))
            language = None
        if not language:
            log.warning(
                "language_id_fallback",
                reason="undetected",
                language=self._fallback_language(),
            )
            return self._fallback("undetected")
        constrained = pick_allowed_language(
            language,
            self.allowed_languages,
            self._fallback_language(),
            self._last_probs,
        )
        reason = "detected"
        if self.allowed_languages and constrained != language:
            reason = "constrained"
            log.info(
                "language_id_constrained",
                detected=language,
                language=constrained,
                allowed=list(self.allowed_languages),
            )
        confidence = self._confidence_for(constrained)
        return LanguageDetection(
            language=constrained,
            fallback=False,
            reason=reason,
            confidence=confidence,
        )

    def _confidence_for(self, language: str) -> float | None:
        code = (language or "").strip().lower()
        if not code:
            return None
        for candidate, score in self._last_probs:
            if str(candidate).strip().lower() != code:
                continue
            try:
                value = float(score)
            except (TypeError, ValueError):
                return None
            return max(0.0, min(1.0, value))
        return None

    def _fallback_language(self) -> str:
        return pick_allowed_language(
            self.fallback_language,
            self.allowed_languages,
            self.fallback_language,
        )

    def _fallback(self, reason: str) -> LanguageDetection:
        return LanguageDetection(
            language=self._fallback_language(),
            fallback=True,
            reason=reason,
        )

    def _detect_with_model(self, pcm: bytes, sample_rate: int) -> str | None:
        if sample_rate != 16000:
            raise ASRError(f"tinyasr expects 16000 Hz PCM, got {sample_rate}")
        model = self._model
        if model is None:
            return None
        self._last_probs = []
        allowed = intersect_languages(self.allowed_languages, TINYLID_LANGUAGES)
        if hasattr(model, "stream"):
            language = None
            max_chunk = 16000 * 2
            stream_kwargs: dict[str, Any] = {}
            if len(allowed) == 1:
                stream_kwargs["language"] = allowed[0]
            elif allowed:
                stream_kwargs["language"] = allowed
            try:
                stream_cm = model.stream(**stream_kwargs)
            except TypeError:
                stream_cm = model.stream()
            with stream_cm as stream:
                offset = 0
                while offset < len(pcm):
                    chunk = pcm[offset : offset + max_chunk]
                    if len(chunk) % 2:
                        chunk = chunk[:-1]
                    if not chunk:
                        break
                    for event in stream.push(chunk):
                        code = getattr(event, "code", None)
                        self._capture_event_probs(event)
                        if code:
                            language = str(code)
                    offset += max_chunk
                for event in stream.finish():
                    code = getattr(event, "code", None)
                    self._capture_event_probs(event)
                    if code:
                        language = str(code)
            return language
        samples = np.frombuffer(pcm, dtype=np.int16)
        detect_kwargs: dict[str, Any] = {"sample_rate": sample_rate}
        if allowed:
            detect_kwargs["languages"] = allowed
        try:
            result = model.detect(samples, **detect_kwargs)
        except TypeError:
            result = model.detect(samples, sample_rate=sample_rate)
        probs = getattr(result, "probabilities", None) or getattr(result, "probs", None)
        if isinstance(probs, dict):
            self._last_probs = [(str(code), float(score)) for code, score in probs.items()]
        return getattr(result, "language", None) or str(result)

    def _capture_event_probs(self, event: Any) -> None:
        probs = getattr(event, "probabilities", None) or getattr(event, "probs", None)
        if isinstance(probs, dict):
            self._last_probs = [(str(code), float(score)) for code, score in probs.items()]

    def _detect_with_whisper(self, pcm: bytes, sample_rate: int) -> str | None:
        if sample_rate != 16000:
            raise ASRError(f"whisper expects 16000 Hz PCM, got {sample_rate}")
        engine = self._whisper
        if engine is None:
            return None
        engine.allowed_languages = self.allowed_languages
        detect = getattr(engine, "detect_language", None)
        if callable(detect):
            language = detect(pcm, sample_rate)
            self._last_probs = list(getattr(engine, "last_language_probs", []) or [])
            return language
        engine.transcribe(pcm, sample_rate)
        return engine.last_language
