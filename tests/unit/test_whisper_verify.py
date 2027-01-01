from pathlib import Path

import pytest

from voicebridge.asr.whisper_engine import WhisperError, verify_whisper_dir, whisper_model_dir
from voicebridge.ui.avatar_state import AvatarState, dot_style


def test_verify_whisper_dir_missing(tmp_path: Path) -> None:
    with pytest.raises(WhisperError, match="missing"):
        verify_whisper_dir(tmp_path / "nope")


def test_whisper_model_dir_name() -> None:
    assert whisper_model_dir().name == "faster-whisper-small"


def test_avatar_error_and_translating_dots() -> None:
    radius, color = dot_style(AvatarState.ERROR, 0, 1)
    assert color == "#f87171"
    radius, color = dot_style(AvatarState.TRANSLATING, 2, 4)
    assert color == "#a78bfa"
    assert radius >= 5


def test_app_permission_dialog(monkeypatch) -> None:
    from voicebridge.app import _show_permission_dialog
    from voicebridge.platform.detector import Platform

    monkeypatch.setattr("voicebridge.app.detect_platform", lambda: Platform.LINUX)
    monkeypatch.setattr(
        "tkinter.messagebox.showwarning",
        lambda title, message: None,
    )
    _show_permission_dialog("missing")
