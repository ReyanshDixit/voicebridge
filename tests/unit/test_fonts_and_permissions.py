import pytest
from pydantic import ValidationError

from voicebridge.platform.permissions import (
    PermissionStatus,
    missing_permission_message,
)
from voicebridge.settings.schema import Settings
from voicebridge.ui.fonts import pick_font_family


def test_hindi_font_prefers_devanagari_when_available() -> None:
    available = {"DejaVu Sans", "Noto Sans Devanagari", "FreeSans"}
    assert pick_font_family("hi", available) == "Noto Sans Devanagari"


def test_missing_permission_message_lists_grant_steps() -> None:
    message = missing_permission_message(
        [
            PermissionStatus("Microphone", False, "Enable Microphone"),
            PermissionStatus("Accessibility", True, "Enable Accessibility"),
            PermissionStatus("Input Monitoring", False, "Enable Input Monitoring"),
        ]
    )
    assert "Microphone" in message
    assert "Input Monitoring" in message
    assert "- Accessibility:" not in message


def test_silence_seconds_default_and_bounds() -> None:
    assert Settings().silence_seconds == 0.65
    Settings(silence_seconds=0.3)
    Settings(silence_seconds=3.0)
    with pytest.raises(ValidationError):
        Settings(silence_seconds=0.1)
    with pytest.raises(ValidationError):
        Settings(silence_seconds=4.0)
