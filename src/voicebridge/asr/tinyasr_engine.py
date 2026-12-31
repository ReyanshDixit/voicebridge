import importlib
import os
from pathlib import Path
from typing import Any

import numpy as np

from voicebridge.logging_setup import get_logger

log = get_logger(__name__)


class ASRError(RuntimeError):
    pass


def _import_tinyasr() -> Any:
    try:
        return importlib.import_module("tinyasr")
    except ImportError as exc:
        raise ASRError(
            "tinyasr is not installed. Install the asr extra with "
            "pip install -e '.[asr]' (tinyasr>=0.3.0), or set "
            "VOICEBRIDGE_ASR_HF_REPO and run voicebridge download-models "
            "to fetch model packs from Hugging Face."
        ) from exc


class ASREngine:
    def __init__(self, model_path: Path | None = None, language: str | None = None) -> None:
        self.model_path = model_path
        self.language = language
        self._api: Any = None

    def _ensure(self) -> None:
        if self._api is not None:
            return
        mod = _import_tinyasr()
        if self.model_path is None:
            self.model_path = self._ensure_models()
        kwargs = {}
        if self.model_path is not None:
            kwargs["model_path"] = str(self.model_path)
        self._api = mod.TinyASR(**kwargs)

    def _ensure_models(self) -> Path | None:
        from voicebridge.config import models_dir

        target = models_dir()
        if any(target.iterdir()):
            return target
        try:
            download_default_models(target)
        except Exception as exc:
            log.warning("tinyasr_auto_download_failed", error=str(exc))
            return None
        return target if any(target.iterdir()) else None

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
    target.mkdir(parents=True, exist_ok=True)
    try:
        mod = _import_tinyasr()
    except ASRError:
        mod = None
    if mod is not None and hasattr(mod, "download_models"):
        mod.download_models(str(target))
        return
    repo_id = os.environ.get("VOICEBRIDGE_ASR_HF_REPO", "").strip()
    if not repo_id:
        raise ASRError(
            "No download_models helper available and no ASR model source "
            "configured. Manually place INT4 model packs in "
            f"{target}, or set VOICEBRIDGE_ASR_HF_REPO to a "
            "Hugging Face model repository and install the asr extra "
            "with pip install -e '.[asr]', then retry download-models. "
            f"Models are expected under {target}."
        )
    try:
        hub = importlib.import_module("huggingface_hub")
    except ImportError as exc:
        raise ASRError(
            "huggingface-hub not installed. Run: pip install -e '.[asr]'"
        ) from exc
    hub.snapshot_download(repo_id=repo_id, local_dir=str(target))
    log.info("asr_models_downloaded", repo=repo_id, target=str(target))
