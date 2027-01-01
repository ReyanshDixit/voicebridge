from pathlib import Path
from types import SimpleNamespace

from voicebridge.asr.tinyasr_engine import ASREngine, download_default_models, verify_download_dir


class FakeStream:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return None

    def push(self, chunk):
        word = SimpleNamespace(text="hello")
        event = SimpleNamespace(code="en", words=[word], open=None, tail=None)
        return [event]

    def finish(self):
        return []

    def close(self):
        return None


class FakeModel:
    def __init__(self, ref) -> None:
        self.ref = ref

    def stream(self, **kwargs):
        return FakeStream()


def test_tinyasr_stream_transcribe(monkeypatch, tmp_path: Path) -> None:
    engine = ASREngine(model_path=tmp_path / "model.bin", language="en")
    (tmp_path / "model.bin").write_bytes(b"abc")
    engine._api = FakeModel("en")
    pcm = b"\x00\x10" * 800
    assert "hello" in engine.transcribe(pcm, 16000)
    engine.begin_live("en")
    engine.push_live(pcm)
    assert engine.finish_live()
    engine.close_live()
    assert engine.supports_streaming() is True
    engine.warmup()


def test_download_default_models_with_fake_tinyasr(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(
        "voicebridge.asr.tinyasr_engine._import_tinyasr",
        lambda: SimpleNamespace(Model=FakeModel),
    )
    monkeypatch.setattr(
        "voicebridge.asr.tinyasr_engine.verify_tinyasr_cache",
        lambda model_ids=(): None,
    )
    download_default_models(tmp_path)
    verify_download_dir(tmp_path)
    assert (tmp_path / ".voicebridge-complete").exists()


def test_tinyasr_event_words() -> None:
    engine = ASREngine()
    event = SimpleNamespace(words=[SimpleNamespace(text="hi"), SimpleNamespace(text="")])
    assert engine._event_words(event) == ["hi"]
