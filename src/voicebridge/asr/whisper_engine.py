import hashlib
import importlib
from pathlib import Path
from typing import Any

import numpy as np

from voicebridge.languages import pick_allowed_language
from voicebridge.logging_setup import get_logger

log = get_logger(__name__)

WHISPER_MODEL_ID = "Systran/faster-whisper-small"
WHISPER_MODEL_REVISION = "536b0662742c02347bc0e980a01041f333bce120"
WHISPER_FILE_HASHES = {
    "config.json": "b55496ac7940a7ae47d2c01eab40edfd8701feec1229d9cce3b40014383fb828",
    "tokenizer.json": "fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab",
    "vocabulary.txt": "34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913",
    "model.bin": "3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671",
}
WHISPER_FILE_SIZES = {
    "config.json": 2370,
    "tokenizer.json": 2203239,
    "vocabulary.txt": 459861,
    "model.bin": 483546902,
}


class WhisperError(RuntimeError):
    pass


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def whisper_model_dir() -> Path:
    from voicebridge.config import models_dir

    return models_dir() / "faster-whisper-small"


def verify_whisper_dir(target: Path) -> None:
    if not target.is_dir():
        raise WhisperError(f"whisper model directory missing: {target}")
    for name, expected in WHISPER_FILE_HASHES.items():
        path = target / name
        if not path.is_file():
            raise WhisperError(f"whisper model file missing: {name}")
        size = path.stat().st_size
        if size != WHISPER_FILE_SIZES[name]:
            raise WhisperError(f"whisper model file size mismatch: {name}")
        digest = _sha256_file(path)
        if digest != expected:
            raise WhisperError(f"whisper model file hash mismatch: {name}")
    marker = target / ".voicebridge-complete"
    if marker.exists():
        recorded = marker.read_text(encoding="utf-8").strip()
        if recorded and recorded != WHISPER_MODEL_REVISION:
            raise WhisperError("whisper completion marker does not match pinned revision")


def download_whisper_model(target: Path | None = None) -> Path:
    destination = target or whisper_model_dir()
    destination.mkdir(parents=True, exist_ok=True)
    try:
        hub = importlib.import_module("huggingface_hub")
    except ImportError as exc:
        raise WhisperError(
            "huggingface-hub is required to download the Whisper model. "
            "Install the whisper extra with pip install -e '.[whisper]'."
        ) from exc
    hub.snapshot_download(
        repo_id=WHISPER_MODEL_ID,
        revision=WHISPER_MODEL_REVISION,
        local_dir=str(destination),
    )
    verify_whisper_dir(destination)
    (destination / ".voicebridge-complete").write_text(WHISPER_MODEL_REVISION, encoding="utf-8")
    log.info(
        "whisper_model_downloaded",
        repo=WHISPER_MODEL_ID,
        revision=WHISPER_MODEL_REVISION,
        target=str(destination),
    )
    return destination


def whisper_available() -> bool:
    try:
        importlib.import_module("faster_whisper")
        return True
    except Exception:
        return False


class WhisperEngine:
    def __init__(
        self,
        model_path: Path | None = None,
        language: str | None = None,
        compute_type: str = "float32",
        allowed_languages: tuple[str, ...] | list[str] | None = None,
    ) -> None:
        self.model_path = model_path
        self.language = language
        self.compute_type = compute_type
        self.allowed_languages = tuple(allowed_languages or ())
        self._model: Any = None
        self.last_language: str | None = language
        self.last_language_probs: list[tuple[str, float]] = []
        self._live_pcm = bytearray()
        self._live_partial = ""
        self._live_language = language

    def _ensure(self) -> None:
        if self._model is not None:
            return
        try:
            module = importlib.import_module("faster_whisper")
        except ImportError as exc:
            raise WhisperError(
                "faster-whisper is not installed. Install the whisper extra with "
                "pip install -e '.[whisper]'."
            ) from exc
        path = Path(self.model_path) if self.model_path else whisper_model_dir()
        if not (path / "model.bin").is_file():
            download_whisper_model(path)
        verify_whisper_dir(path)
        self.model_path = path
        self._model = module.WhisperModel(
            str(path),
            device="cpu",
            compute_type=self.compute_type,
        )

    def warmup(self) -> None:
        self._ensure()
        silence = np.zeros(16000, dtype=np.float32)
        try:
            segments, info = self._model.transcribe(
                silence,
                language=self.language,
                beam_size=1,
                vad_filter=False,
                task="transcribe",
            )
            list(segments)
            code = getattr(info, "language", None)
            if code:
                self.last_language = str(code)
        except Exception as exc:
            log.warning("whisper_warmup_failed", error=str(exc))

    def supports_streaming(self) -> bool:
        return True

    def begin_live(self, language: str | None = None) -> None:
        self._live_pcm = bytearray()
        self._live_partial = ""
        self._live_language = language or self.language
        self.last_language = self._live_language

    def push_live(self, pcm: bytes) -> str:
        if pcm:
            self._live_pcm.extend(pcm)
        min_bytes = 16000
        if len(self._live_pcm) < min_bytes:
            return self.live_text()
        if len(self._live_pcm) % 32000 > 8000 and self._live_partial:
            return self.live_text()
        try:
            text, language = self._transcribe_pcm(bytes(self._live_pcm), self._live_language)
            self._live_partial = text
            if language:
                self.last_language = language
        except Exception as exc:
            log.warning("whisper_partial_failed", error=str(exc))
        return self.live_text()

    def finish_live(self) -> str:
        pcm = bytes(self._live_pcm)
        self._live_pcm = bytearray()
        if not pcm:
            self._live_partial = ""
            return ""
        text, language = self._transcribe_pcm(pcm, self._live_language)
        if language:
            self.last_language = language
        self._live_partial = ""
        return text

    def close_live(self) -> None:
        self._live_pcm = bytearray()
        self._live_partial = ""

    def live_text(self) -> str:
        return self._live_partial.strip()

    def transcribe(self, pcm: bytes, sample_rate: int) -> str:
        if not pcm:
            raise WhisperError("refusing to transcribe empty PCM")
        if sample_rate != 16000:
            raise WhisperError(f"whisper expects 16000 Hz PCM, got {sample_rate}")
        text, language = self._transcribe_pcm(pcm, self.language)
        if language:
            self.last_language = language
        return text

    def translate_to_english(
        self,
        pcm: bytes,
        sample_rate: int,
        language: str | None = None,
    ) -> str:
        if not pcm:
            raise WhisperError("refusing to translate empty PCM")
        if sample_rate != 16000:
            raise WhisperError(f"whisper expects 16000 Hz PCM, got {sample_rate}")
        text, detected = self._transcribe_pcm(
            pcm,
            language or self.language,
            task="translate",
        )
        if detected:
            self.last_language = detected
        return text

    def detect_language(self, pcm: bytes, sample_rate: int) -> str | None:
        if sample_rate != 16000:
            raise WhisperError(f"whisper expects 16000 Hz PCM, got {sample_rate}")
        if not pcm:
            return None
        self._ensure()
        samples = np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768.0
        language, _probability, probs = self._model.detect_language(samples)
        parsed = [(str(code), float(score)) for code, score in probs]
        self.last_language_probs = parsed
        chosen = pick_allowed_language(
            str(language) if language else None,
            () if self.language else self.allowed_languages,
            self.language or "en",
            parsed,
        )
        self.last_language = chosen
        return chosen

    def _candidate_language(self, pcm: bytes, language: str | None) -> str | None:
        if language:
            return language
        if self.language:
            return self.language
        if not self.allowed_languages:
            return None
        if len(self.allowed_languages) == 1:
            return self.allowed_languages[0]
        detected = self.detect_language(pcm, 16000)
        return detected

    def _transcribe_pcm(
        self,
        pcm: bytes,
        language: str | None,
        task: str = "transcribe",
    ) -> tuple[str, str | None]:
        self._ensure()
        samples = np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768.0
        chosen: str | None
        if task == "translate" and language:
            chosen = language
        else:
            chosen = self._candidate_language(pcm, language)
        kwargs: dict[str, Any] = {
            "beam_size": 5,
            "vad_filter": False,
            "without_timestamps": True,
            "task": task,
            "temperature": 0.0,
            "condition_on_previous_text": False,
        }
        if chosen:
            kwargs["language"] = chosen
        segments, info = self._model.transcribe(samples, **kwargs)
        text = " ".join(segment.text.strip() for segment in segments if segment.text).strip()
        detected = getattr(info, "language", None)
        resolved = chosen or (str(detected) if detected else language)
        if resolved and not self.language and self.allowed_languages:
            resolved = pick_allowed_language(
                resolved,
                self.allowed_languages,
                self.allowed_languages[0],
                self.last_language_probs,
            )
        return text, resolved
