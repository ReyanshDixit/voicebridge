from dataclasses import dataclass
from typing import Any

import numpy as np

from voicebridge.asr.tinyasr_engine import ASRError, _import_tinyasr
from voicebridge.logging_setup import get_logger

log = get_logger(__name__)


@dataclass(frozen=True)
class LanguageDetection:
    language: str
    fallback: bool
    reason: str = ""


class LanguageIdentifier:
    def __init__(self, fallback_language: str = "en", backend: str = "tinyasr") -> None:
        self.fallback_language = fallback_language
        self.backend = backend
        self._model = None
        self._unavailable = False
        self._whisper: Any = None

    def _ensure(self) -> None:
        if self.backend == "whisper":
            if self._whisper is not None or self._unavailable:
                return
            try:
                from voicebridge.asr.whisper_engine import WhisperEngine

                self._whisper = WhisperEngine()
                self._whisper.warmup()
            except Exception as exc:
                log.warning("language_id_unavailable", error=str(exc))
                self._unavailable = True
            return
        if self._model is not None or self._unavailable:
            return
        try:
            mod = _import_tinyasr()
            if hasattr(mod, "Model"):
                self._model = mod.Model("en-es-it-pt")
            elif hasattr(mod, "TinyLID"):
                self._model = mod.TinyLID()
            else:
                self._unavailable = True
        except (ASRError, Exception) as exc:
            log.warning("language_id_unavailable", error=str(exc))
            self._unavailable = True
            self._model = None

    def warmup(self) -> None:
        self._ensure()
        if self._whisper is not None:
            self._whisper.warmup()

    def detect(self, pcm: bytes, sample_rate: int) -> LanguageDetection:
        self._ensure()
        whisper_ready = self.backend == "whisper" and self._whisper is not None
        if self._model is None and not whisper_ready:
            log.warning(
                "language_id_fallback",
                reason="tinylid_unavailable",
                language=self.fallback_language,
            )
            return LanguageDetection(
                language=self.fallback_language,
                fallback=True,
                reason="tinylid_unavailable",
            )
        if not pcm:
            log.warning(
                "language_id_fallback",
                reason="empty_audio",
                language=self.fallback_language,
            )
            return LanguageDetection(
                language=self.fallback_language,
                fallback=True,
                reason="empty_audio",
            )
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
                language=self.fallback_language,
            )
            return LanguageDetection(
                language=self.fallback_language,
                fallback=True,
                reason="undetected",
            )
        return LanguageDetection(language=language, fallback=False)

    def _detect_with_model(self, pcm: bytes, sample_rate: int) -> str | None:
        if sample_rate != 16000:
            raise ASRError(f"tinyasr expects 16000 Hz PCM, got {sample_rate}")
        model = self._model
        if model is None:
            return None
        if hasattr(model, "stream"):
            language = None
            max_chunk = 16000 * 2
            with model.stream() as stream:
                offset = 0
                while offset < len(pcm):
                    chunk = pcm[offset : offset + max_chunk]
                    if len(chunk) % 2:
                        chunk = chunk[:-1]
                    if not chunk:
                        break
                    for event in stream.push(chunk):
                        code = getattr(event, "code", None)
                        if code:
                            language = str(code)
                    offset += max_chunk
                for event in stream.finish():
                    code = getattr(event, "code", None)
                    if code:
                        language = str(code)
            return language
        samples = np.frombuffer(pcm, dtype=np.int16)
        result = model.detect(samples, sample_rate=sample_rate)
        return getattr(result, "language", None) or str(result)

    def _detect_with_whisper(self, pcm: bytes, sample_rate: int) -> str | None:
        if sample_rate != 16000:
            raise ASRError(f"whisper expects 16000 Hz PCM, got {sample_rate}")
        engine = self._whisper
        if engine is None:
            return None
        engine.transcribe(pcm, sample_rate)
        return engine.last_language
