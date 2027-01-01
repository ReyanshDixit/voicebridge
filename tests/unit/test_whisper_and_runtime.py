from pathlib import Path

import pytest

from voicebridge.asr.factory import resolve_asr_backend
from voicebridge.asr.whisper_engine import (
    WHISPER_FILE_HASHES,
    WHISPER_MODEL_REVISION,
    WhisperError,
    verify_whisper_dir,
)
from voicebridge.logging_setup import redact_event_dict
from voicebridge.platform.autostart import linux_desktop_path, set_launch_at_login


def test_whisper_revision_and_hashes_are_pinned() -> None:
    assert len(WHISPER_MODEL_REVISION) == 40
    assert WHISPER_FILE_HASHES["model.bin"].startswith("3e305921")
    assert set(WHISPER_FILE_HASHES) == {
        "config.json",
        "tokenizer.json",
        "vocabulary.txt",
        "model.bin",
    }


def test_whisper_hash_mismatch(tmp_path: Path) -> None:
    for name in WHISPER_FILE_HASHES:
        (tmp_path / name).write_bytes(b"abc")
    with pytest.raises(WhisperError):
        verify_whisper_dir(tmp_path)


def test_resolve_asr_backend_falls_back(monkeypatch) -> None:
    monkeypatch.setattr("voicebridge.asr.factory.whisper_available", lambda: False)
    assert resolve_asr_backend("auto", "hi") == "tinyasr"
    assert resolve_asr_backend("whisper", "hi") == "tinyasr"
    monkeypatch.setattr("voicebridge.asr.factory.whisper_available", lambda: True)
    assert resolve_asr_backend("auto", None) == "whisper"
    assert resolve_asr_backend("tinyasr", "en") == "tinyasr"


def test_log_redaction() -> None:
    event = redact_event_dict(
        None,
        "info",
        {"event": "heard", "source_text": "mera naam reyansh hai", "language": "hi"},
    )
    assert event["source_text"] == "[redacted]"
    assert event["language"] == "hi"


def test_linux_autostart_roundtrip(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr("voicebridge.platform.autostart.sys.platform", "linux")
    desktop = tmp_path / "autostart" / "voicebridge.desktop"
    monkeypatch.setattr(
        "voicebridge.platform.autostart.linux_desktop_path",
        lambda: desktop,
    )
    set_launch_at_login(True)
    assert desktop.is_file()
    set_launch_at_login(False)
    assert not desktop.exists()
    assert linux_desktop_path().name == "voicebridge.desktop"
