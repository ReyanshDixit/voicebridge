from pathlib import Path
from typing import Optional

import numpy as np

from voicebridge.logging_setup import get_logger


log = get_logger(__name__)


class ASRError(RuntimeError):
    pass


def _import_tinyasr():
    try:
        import tinyasr  # type: ignore
        return tinyasr
    except ImportError as exc:
        raise ASRError(
            "tinyasr package not installed. Run: pip install -e '.[asr]'"
        ) from exc


class ASREngine:
    def __init__(self, model_path: Optional[Path] = None, language: Optional[str] = None) -> None:
        self.model_path = model_path
        self.language = language
        self._api = None

    def _ensure(self) -> None:
        if self._api is not None:
            return
        mod = _import_tinyasr()
        kwargs = {}
        if self.model_path is not None:
            kwargs["model_path"] = str(self.model_path)
        self._api = mod.TinyASR(**kwargs)

    def transcribe(self, pcm: bytes, sample_rate: int) -> str:
        self._ensure()
        if sample_rate != 16000:
            raise ASRError(f"tinyasr expects 16000 Hz PCM, got {sample_rate}")
        result = self._api.transcribe(
            np.frombuffer(pcm, dtype=np.int16),
            language=self.language,
        )
        return getattr(result, "text", str(result))

    def supports_streaming(self) -> bool:
        try:
            mod = _import_tinyasr()
            return hasattr(mod, "TinyASRStream")
        except ASRError:
            return False


def download_default_models(target: Path) -> None:
    mod = _import_tinyasr()
    target.mkdir(parents=True, exist_ok=True)
    if hasattr(mod, "download_models"):
        mod.download_models(str(target))
        return
    log.warning("tinyasr_no_download_helper", hint="Manually fetch INT4 packs to target dir")
