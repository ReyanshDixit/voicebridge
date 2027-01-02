from pathlib import Path
from types import SimpleNamespace

import pytest

from voicebridge.asr.whisper_engine import (
    WHISPER_MODEL_REVISION,
    WhisperEngine,
    WhisperError,
    download_whisper_model,
    verify_whisper_dir,
    whisper_available,
    whisper_model_dir,
)


class FakeWhisperModel:
    def __init__(self, path, device=None, compute_type=None) -> None:
        self.path = path

    def transcribe(self, samples, **kwargs):
        task = kwargs.get("task", "transcribe")
        text = "My name is Sukamal." if task == "translate" else "नमस्ते"
        language = kwargs.get("language") or "hi"
        return [SimpleNamespace(text=text)], SimpleNamespace(language=language)

    def detect_language(self, samples):
        return "hi", 0.9, [("hi", 0.9), ("en", 0.08), ("fr", 0.02)]


def test_whisper_available_false_without_extra(monkeypatch) -> None:
    import voicebridge.asr.whisper_engine as whisper

    monkeypatch.setattr(
        whisper.importlib,
        "import_module",
        lambda name: (
            (_ for _ in ()).throw(ImportError("missing"))
            if name == "faster_whisper"
            else __import__(name)
        ),
    )
    assert whisper_available() is False


def test_verify_whisper_dir_file_errors(tmp_path: Path) -> None:
    tmp_path.mkdir(exist_ok=True)
    with pytest.raises(WhisperError, match="missing"):
        verify_whisper_dir(tmp_path)
    for name in ("config.json", "tokenizer.json", "vocabulary.txt", "model.bin"):
        (tmp_path / name).write_bytes(b"abc")
    with pytest.raises(WhisperError, match="size"):
        verify_whisper_dir(tmp_path)


def test_verify_whisper_marker_mismatch(monkeypatch, tmp_path: Path) -> None:
    import voicebridge.asr.whisper_engine as whisper

    monkeypatch.setattr(whisper, "WHISPER_FILE_HASHES", {"config.json": "x"})
    monkeypatch.setattr(whisper, "WHISPER_FILE_SIZES", {"config.json": 3})
    monkeypatch.setattr(whisper, "_sha256_file", lambda path: "x")
    (tmp_path / "config.json").write_bytes(b"abc")
    (tmp_path / ".voicebridge-complete").write_text("nope", encoding="utf-8")
    with pytest.raises(WhisperError, match="marker"):
        verify_whisper_dir(tmp_path)
    (tmp_path / ".voicebridge-complete").write_text(WHISPER_MODEL_REVISION, encoding="utf-8")
    verify_whisper_dir(tmp_path)


def test_download_whisper_model_mocked(monkeypatch, tmp_path: Path) -> None:
    import voicebridge.asr.whisper_engine as whisper

    class Hub:
        def snapshot_download(self, repo_id, revision, local_dir):
            Path(local_dir, "model.bin").write_bytes(b"abc")

    monkeypatch.setattr(
        whisper.importlib,
        "import_module",
        lambda name: Hub() if name == "huggingface_hub" else __import__(name),
    )
    monkeypatch.setattr(whisper, "verify_whisper_dir", lambda target: None)
    path = download_whisper_model(tmp_path)
    assert path == tmp_path
    marker = (tmp_path / ".voicebridge-complete").read_text(encoding="utf-8")
    assert marker == WHISPER_MODEL_REVISION


def test_download_whisper_requires_hub(monkeypatch, tmp_path: Path) -> None:
    import voicebridge.asr.whisper_engine as whisper

    monkeypatch.setattr(
        whisper.importlib,
        "import_module",
        lambda name: (
            (_ for _ in ()).throw(ImportError("no hub"))
            if name == "huggingface_hub"
            else __import__(name)
        ),
    )
    with pytest.raises(WhisperError, match="huggingface-hub"):
        download_whisper_model(tmp_path)


def test_whisper_ensure_warmup_detect_and_translate(monkeypatch, tmp_path: Path) -> None:
    import voicebridge.asr.whisper_engine as whisper

    (tmp_path / "model.bin").write_bytes(b"abc")
    monkeypatch.setattr(
        whisper.importlib,
        "import_module",
        lambda name: (
            SimpleNamespace(WhisperModel=FakeWhisperModel)
            if name == "faster_whisper"
            else __import__(name)
        ),
    )
    monkeypatch.setattr(whisper, "verify_whisper_dir", lambda target: None)
    engine = WhisperEngine(model_path=tmp_path, allowed_languages=("en", "hi"))
    engine.warmup()
    pcm = b"\x00\x10" * 16000
    assert engine.detect_language(pcm, 16000) == "hi"
    assert engine.transcribe(pcm, 16000)
    assert "My name is" in engine.translate_to_english(pcm, 16000, "hi")
    engine.begin_live(None)
    engine.push_live(b"\x00\x10" * 100)
    engine.push_live(pcm)
    assert engine.finish_live()
    engine.close_live()
    assert engine.supports_streaming() is True
    with pytest.raises(WhisperError):
        engine.translate_to_english(b"", 16000)
    with pytest.raises(WhisperError):
        engine.detect_language(pcm, 8000)
    assert whisper_model_dir().name == "faster-whisper-small"


def test_whisper_ensure_missing_extra(monkeypatch, tmp_path: Path) -> None:
    import voicebridge.asr.whisper_engine as whisper

    monkeypatch.setattr(
        whisper.importlib,
        "import_module",
        lambda name: (
            (_ for _ in ()).throw(ImportError("missing"))
            if name == "faster_whisper"
            else __import__(name)
        ),
    )
    engine = WhisperEngine(model_path=tmp_path)
    with pytest.raises(WhisperError, match="not installed"):
        engine.warmup()


def test_whisper_warmup_failure_is_logged(monkeypatch, tmp_path: Path) -> None:
    class Boom(FakeWhisperModel):
        def transcribe(self, samples, **kwargs):
            raise RuntimeError("warmup boom")

    engine = WhisperEngine(model_path=tmp_path, language="en")
    engine._model = Boom(tmp_path)
    engine.warmup()
    engine.begin_live("en")
    engine._live_pcm.extend(b"\x00\x10" * 20000)
    engine._live_partial = "partial"
    assert engine.push_live(b"") == "partial"


def test_whisper_single_allowed_language() -> None:
    engine = WhisperEngine(allowed_languages=("hi",))
    engine._model = FakeWhisperModel("x")
    pcm = b"\x00\x10" * 100
    assert engine._candidate_language(pcm, None) == "hi"
    engine.language = None
    engine.allowed_languages = ()
    assert engine._candidate_language(pcm, None) is None
