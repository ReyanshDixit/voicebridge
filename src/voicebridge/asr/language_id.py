from typing import Optional

import numpy as np

from voicebridge.asr.tinyasr_engine import _import_tinyasr, ASRError
from voicebridge.logging_setup import get_logger


log = get_logger(__name__)


class LanguageIdentifier:
    def __init__(self, fallback_language: str = "en") -> None:
        self.fallback_language = fallback_language
        self._api = None

    def _ensure(self) -> None:
        if self._api is not None:
            return
        try:
            mod = _import_tinyasr()
            if hasattr(mod, "TinyLID"):
                self._api = mod.TinyLID()
            else:
                self._api = None
        except ASRError:
            self._api = None

    def detect(self, pcm: bytes, sample_rate: int) -> str:
        self._ensure()
        if self._api is None:
            log.debug("language_id_fallback", reason="tinylid_unavailable")
            return self.fallback_language
        samples = np.frombuffer(pcm, dtype=np.int16)
        try:
            result = self._api.detect(samples, sample_rate=sample_rate)
            return getattr(result, "language", None) or str(result)
        except Exception as exc:
            log.warning("language_id_error", error=str(exc))
            return self.fallback_language
