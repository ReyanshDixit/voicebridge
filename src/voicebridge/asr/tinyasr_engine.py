import hashlib
import importlib
import json
import os
from pathlib import Path
from typing import Any

import numpy as np

from voicebridge.languages import TINYASR_LANGUAGES, intersect_languages
from voicebridge.logging_setup import get_logger

log = get_logger(__name__)

DEFAULT_MODEL_ID = "en-es-it-pt"
PINNED_TINYASR_REVISION = "c2e03f26442ab2e4b9e14c3919a85eede2f86d84"
REQUIRED_CACHE_IDS = (DEFAULT_MODEL_ID, "silero_vad")


class ASRError(RuntimeError):
    pass


def _offline_requested() -> bool:
    value = os.environ.get("VOICEBRIDGE_ASR_OFFLINE", "").strip().lower()
    return value in {"1", "true", "yes", "on"}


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


def _tinyasr_assets() -> dict[str, Any]:
    try:
        models = importlib.import_module("tinyasr._models")
        assets = getattr(models, "ASSETS", None)
        if isinstance(assets, dict):
            return assets
    except Exception:
        pass
    try:
        resources = importlib.import_module("importlib.resources")
        raw = resources.files("tinyasr").joinpath("models.json").read_text(encoding="utf-8")
        data = json.loads(raw)
        if isinstance(data, dict):
            return data
    except Exception as exc:
        raise ASRError(f"unable to read tinyasr model pins: {exc}") from exc
    raise ASRError("unable to read tinyasr model pins")


def verify_tinyasr_cache(model_ids: tuple[str, ...] = REQUIRED_CACHE_IDS) -> None:
    assets = _tinyasr_assets()
    try:
        platformdirs = importlib.import_module("platformdirs")
        cache = Path(platformdirs.user_cache_path("tinyasr"))
    except Exception as exc:
        raise ASRError(f"unable to locate tinyasr cache: {exc}") from exc
    for name in model_ids:
        asset = assets.get(name)
        if not isinstance(asset, dict):
            raise ASRError(f"tinyasr pin missing for {name}")
        digest = str(asset.get("sha256", ""))
        size = int(asset.get("size", 0))
        url = str(asset.get("url", ""))
        if PINNED_TINYASR_REVISION not in url:
            raise ASRError(f"tinyasr model {name} is not pinned to {PINNED_TINYASR_REVISION}")
        path = cache / f"{digest}.gz"
        if not path.is_file():
            raise ASRError(f"tinyasr model {name} is missing from cache")
        data = path.read_bytes()
        if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
            raise ASRError(f"tinyasr model {name} failed completeness or hash check")


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_download_dir(target: Path) -> None:
    if not target.is_dir():
        raise ASRError(f"model directory missing: {target}")
    files = [path for path in target.rglob("*") if path.is_file()]
    if not files:
        raise ASRError(f"model download incomplete: {target} is empty")
    expected = os.environ.get("VOICEBRIDGE_ASR_SHA256", "").strip().lower()
    marker = target / ".voicebridge-complete"
    if expected:
        matched = any(_sha256_file(path) == expected for path in files)
        if not matched:
            raise ASRError("downloaded model hash does not match VOICEBRIDGE_ASR_SHA256")
    if marker.exists():
        recorded = marker.read_text(encoding="utf-8").strip()
        if recorded and recorded != PINNED_TINYASR_REVISION:
            revision = os.environ.get("VOICEBRIDGE_ASR_HF_REVISION", "").strip()
            if recorded != revision:
                raise ASRError("model completion marker does not match pinned revision")


def _write_complete_marker(target: Path, revision: str) -> None:
    target.mkdir(parents=True, exist_ok=True)
    (target / ".voicebridge-complete").write_text(revision, encoding="utf-8")


class ASREngine:
    def __init__(
        self,
        model_path: Path | None = None,
        language: str | None = None,
        model_id: str = DEFAULT_MODEL_ID,
        allowed_languages: tuple[str, ...] | list[str] | None = None,
        offline: bool | None = None,
    ) -> None:
        self.model_path = model_path
        self.language = language
        self.model_id = model_id
        self.allowed_languages = tuple(allowed_languages or ())
        self.offline = _offline_requested() if offline is None else bool(offline)
        self._api: Any = None
        self.last_language: str | None = language
        self._live_stream: Any = None
        self._live_words: list[str] = []
        self._live_partial = ""

    def _stream_language(self, language: str | None = None) -> str | tuple[str, ...] | None:
        chosen = language or self.language
        if chosen:
            return chosen
        allowed = intersect_languages(self.allowed_languages, TINYASR_LANGUAGES)
        if not allowed:
            return None
        if len(allowed) == 1:
            return allowed[0]
        return allowed

    def _ensure(self) -> None:
        if self._api is not None:
            return
        try:
            mod = _import_tinyasr()
            if self.model_path is None:
                self.model_path = self._ensure_models()
            if hasattr(mod, "Model"):
                model_ref: str | Path
                if self.model_path is not None and Path(self.model_path).is_file():
                    model_ref = Path(self.model_path)
                else:
                    model_ref = self.model_id
                try:
                    self._api = mod.Model(model_ref, offline=self.offline)
                except TypeError:
                    self._api = mod.Model(model_ref)
                verify_tinyasr_cache((self.model_id, "silero_vad"))
                log.info("tinyasr_model_loaded", model=self.model_id, offline=self.offline)
                return
            kwargs = {}
            if self.model_path is not None:
                kwargs["model_path"] = str(self.model_path)
            self._api = mod.TinyASR(**kwargs)
            log.info("tinyasr_model_loaded", model=self.model_id, offline=self.offline)
        except ASRError:
            raise
        except Exception as exc:
            log.error("tinyasr_model_load_failed", error=str(exc), offline=self.offline)
            raise ASRError(f"tinyasr model load failed: {exc}") from exc

    def warmup(self) -> None:
        self._ensure()

    def supports_streaming(self) -> bool:
        try:
            self._ensure()
            return hasattr(self._api, "stream")
        except ASRError:
            return False

    def begin_live(self, language: str | None = None) -> None:
        self._ensure()
        self.close_live()
        self._live_words = []
        self._live_partial = ""
        self.last_language = language or self.language
        if not hasattr(self._api, "stream"):
            return
        stream_kwargs = {}
        chosen = self._stream_language(language)
        if chosen:
            stream_kwargs["language"] = chosen
        self._live_stream = self._api.stream(**stream_kwargs)
        self._live_stream.__enter__()

    def push_live(self, pcm: bytes) -> str:
        if self._live_stream is None or not pcm:
            return self.live_text()
        chunk = pcm if len(pcm) % 2 == 0 else pcm[:-1]
        if not chunk:
            return self.live_text()
        max_chunk = 16000 * 2
        offset = 0
        while offset < len(chunk):
            piece = chunk[offset : offset + max_chunk]
            for event in self._live_stream.push(piece):
                self._consume_live_event(event)
            offset += max_chunk
        return self.live_text()

    def finish_live(self) -> str:
        if self._live_stream is None:
            return " ".join(self._live_words).strip()
        try:
            for event in self._live_stream.finish():
                self._consume_live_event(event)
        finally:
            self.close_live()
        self._live_partial = ""
        return " ".join(part for part in self._live_words if part).strip()

    def close_live(self) -> None:
        stream = self._live_stream
        self._live_stream = None
        if stream is None:
            return
        try:
            stream.__exit__(None, None, None)
        except Exception:
            try:
                stream.close()
            except Exception:
                return

    def live_text(self) -> str:
        parts = [part for part in self._live_words if part]
        if self._live_partial:
            parts.append(self._live_partial)
        return " ".join(parts).strip()

    def _consume_live_event(self, event: Any) -> None:
        code = getattr(event, "code", None)
        if code:
            self.last_language = str(code)
        words = self._event_words(event)
        if getattr(event, "open", None) is not None or getattr(event, "tail", None) is not None:
            open_words = [
                str(getattr(word, "text", word)) for word in (getattr(event, "open", ()) or ())
            ]
            tail_words = [
                str(getattr(word, "text", word)) for word in (getattr(event, "tail", ()) or ())
            ]
            self._live_partial = " ".join(open_words + tail_words).strip()
            return
        if words:
            self._live_words.extend(words)
            self._live_partial = ""

    def _ensure_models(self) -> Path | None:
        from voicebridge.config import models_dir

        target = models_dir()
        marker = target / ".voicebridge-complete"
        if marker.exists():
            try:
                verify_download_dir(target)
                verify_tinyasr_cache((self.model_id, "silero_vad"))
                return target
            except ASRError as exc:
                log.warning("tinyasr_cache_corrupt", error=str(exc), target=str(target))
                if self.offline:
                    log.warning("tinyasr_offline_cache_unusable", target=str(target))
                    return None
        if self.offline:
            log.warning("tinyasr_offline_models_missing", target=str(target))
            return None
        try:
            download_default_models(target)
        except Exception as exc:
            log.warning("tinyasr_auto_download_failed", error=str(exc))
            return None
        return target if (target / ".voicebridge-complete").exists() else None

    def transcribe(self, pcm: bytes, sample_rate: int) -> str:
        if not pcm:
            raise ASRError("refusing to transcribe empty PCM")
        self._ensure()
        if sample_rate != 16000:
            raise ASRError(f"tinyasr expects 16000 Hz PCM, got {sample_rate}")
        if hasattr(self._api, "stream"):
            return self._transcribe_stream(pcm)
        result = self._api.transcribe(
            np.frombuffer(pcm, dtype=np.int16),
            language=self._stream_language(),
        )
        return getattr(result, "text", str(result))

    def _transcribe_stream(self, pcm: bytes) -> str:
        words: list[str] = []
        language = self._stream_language()
        max_chunk = 16000 * 2
        stream_kwargs = {"language": language} if language else {}
        with self._api.stream(**stream_kwargs) as stream:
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
                        self.last_language = str(code)
                    words.extend(self._event_words(event))
                offset += max_chunk
            for event in stream.finish():
                code = getattr(event, "code", None)
                if code:
                    self.last_language = str(code)
                words.extend(self._event_words(event))
        return " ".join(part for part in words if part).strip()

    def _event_words(self, event: Any) -> list[str]:
        payload = getattr(event, "words", None)
        if not payload:
            return []
        texts = []
        for word in payload:
            text = getattr(word, "text", None)
            if text:
                texts.append(str(text))
        return texts


def download_default_models(target: Path) -> None:
    target.mkdir(parents=True, exist_ok=True)
    try:
        mod = _import_tinyasr()
    except ASRError:
        mod = None
    if mod is not None and hasattr(mod, "Model"):
        mod.Model(DEFAULT_MODEL_ID)
        verify_tinyasr_cache()
        _write_complete_marker(target, PINNED_TINYASR_REVISION)
        log.info("asr_models_downloaded", model=DEFAULT_MODEL_ID, target=str(target))
        return
    if mod is not None and hasattr(mod, "download_models"):
        mod.download_models(str(target))
        verify_download_dir(target)
        _write_complete_marker(target, PINNED_TINYASR_REVISION)
        return
    repo_id = os.environ.get("VOICEBRIDGE_ASR_HF_REPO", "").strip()
    revision = os.environ.get("VOICEBRIDGE_ASR_HF_REVISION", "").strip()
    if not repo_id:
        raise ASRError(
            "No download_models helper available and no ASR model source "
            "configured. Manually place INT4 model packs in "
            f"{target}, or set VOICEBRIDGE_ASR_HF_REPO to a "
            "Hugging Face model repository and install the asr extra "
            "with pip install -e '.[asr]', then retry download-models. "
            f"Models are expected under {target}."
        )
    if not revision:
        raise ASRError(
            "VOICEBRIDGE_ASR_HF_REVISION must pin a Hugging Face revision "
            "before models are downloaded."
        )
    try:
        hub = importlib.import_module("huggingface_hub")
    except ImportError as exc:
        raise ASRError("huggingface-hub not installed. Run: pip install -e '.[asr]'") from exc
    hub.snapshot_download(repo_id=repo_id, revision=revision, local_dir=str(target))
    verify_download_dir(target)
    _write_complete_marker(target, revision)
    log.info("asr_models_downloaded", repo=repo_id, revision=revision, target=str(target))
