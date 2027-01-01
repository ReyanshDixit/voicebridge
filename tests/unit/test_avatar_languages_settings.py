from pathlib import Path

from voicebridge.languages import (
    ARGOS_LANGUAGE_CODES,
    TINYASR_LANGUAGES,
    WHISPER_LANGUAGE_CODES,
    asr_languages,
    is_known_output_language,
    language_label,
    lid_languages,
    normalize_favorites,
)
from voicebridge.settings.schema import Settings
from voicebridge.settings.store import SettingsStore
from voicebridge.ui.avatar_state import AvatarState, avatar_state_from_runtime, dot_style


def test_language_lists_include_hindi_and_english() -> None:
    assert "en" in ARGOS_LANGUAGE_CODES
    assert "hi" in ARGOS_LANGUAGE_CODES
    assert "hi" in WHISPER_LANGUAGE_CODES
    assert "hi" not in TINYASR_LANGUAGES
    assert "en" in TINYASR_LANGUAGES
    assert is_known_output_language("es")
    assert "Hindi" in language_label("hi")
    assert asr_languages("tinyasr") == TINYASR_LANGUAGES
    assert "hi" in asr_languages("whisper")
    assert lid_languages("tinyasr") == ("en", "es", "it", "pt")
    assert "hi" in lid_languages("whisper")


def test_favorites_normalization() -> None:
    assert normalize_favorites(["EN", "hi", "hi", "nope"]) == ["en", "hi"]
    assert normalize_favorites([])[:2] == ["en", "hi"]


def test_settings_multiple_languages_roundtrip(tmp_path: Path) -> None:
    store = SettingsStore(tmp_path / "settings.json")
    original = Settings(
        target_language="hi",
        source_language_override=None,
        favorite_languages=["en", "hi", "es", "ja"],
        enabled=True,
        auto_inject=True,
        preview_enabled=False,
    )
    store.save(original)
    loaded = store.load()
    assert loaded.target_language == "hi"
    assert loaded.source_language_override is None
    assert loaded.favorite_languages == ["en", "hi", "es", "ja"]
    assert loaded.enabled is True
    assert loaded.focus_allowlist


def test_settings_reject_unknown_language() -> None:
    import pytest
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        Settings(target_language="xx")


def test_avatar_state_machine() -> None:
    assert avatar_state_from_runtime(False, "idle") is AvatarState.OFF
    assert avatar_state_from_runtime(True, "idle") is AvatarState.ON_IDLE
    assert avatar_state_from_runtime(True, "listening") is AvatarState.LISTENING
    assert avatar_state_from_runtime(True, "transcribing") is AvatarState.LISTENING
    assert avatar_state_from_runtime(True, "translating") is AvatarState.TRANSLATING
    assert avatar_state_from_runtime(True, "injecting") is AvatarState.TRANSLATING
    assert avatar_state_from_runtime(True, "idle", error=True) is AvatarState.ERROR
    radius, color = dot_style(AvatarState.LISTENING, 0, 3)
    assert radius >= 4
    assert color.startswith("#")
    off_radius, off_color = dot_style(AvatarState.OFF, 1, 0)
    idle_radius, idle_color = dot_style(AvatarState.ON_IDLE, 1, 0)
    assert off_color != idle_color
    assert off_radius != idle_radius or off_color != idle_color
