import json
import os
import stat
import tempfile
from pathlib import Path

import pytest

from voicebridge.core.pipeline import PipelineResult
from voicebridge.settings.schema import Settings
from voicebridge.settings.store import SettingsStore
from voicebridge.translation.api_provider import APIProvider
from voicebridge.ui.preview_window import confirm_preview


def test_settings_corruption_returns_defaults(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    path.write_text("{not-json", encoding="utf-8")
    loaded = SettingsStore(path).load()
    assert loaded.target_language == "en"
    assert loaded.preview_enabled is False
    assert loaded.auto_inject is True
    assert loaded.api_key == ""


def test_settings_invalid_types_return_defaults(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"auto_inject": "maybe"}), encoding="utf-8")
    loaded = SettingsStore(path).load()
    assert loaded.auto_inject is True


def test_settings_file_mode_is_private(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    store = SettingsStore(path)
    store.save(Settings(api_key="secret-key", api_endpoint="https://example.com/translate"))
    if os.name != "nt":
        mode = stat.S_IMODE(path.stat().st_mode)
        assert mode == 0o600
        dir_mode = stat.S_IMODE(path.parent.stat().st_mode)
        assert dir_mode & 0o077 == 0
    loaded = store.load()
    assert loaded.api_key == "secret-key"


def test_http_translation_endpoint_rejected() -> None:
    with pytest.raises(ValueError, match="HTTPS"):
        Settings(api_endpoint="http://example.com/translate")
    with pytest.raises(ValueError, match="HTTPS"):
        APIProvider("http://example.com/translate")


def test_https_translation_endpoint_accepted() -> None:
    settings = Settings(api_endpoint="https://example.com/translate")
    assert settings.api_endpoint.startswith("https://")
    provider = APIProvider("https://example.com/translate")
    assert provider.endpoint.startswith("https://")


def test_preview_does_not_write_transcript_temp_files(monkeypatch) -> None:
    result = PipelineResult(
        source_text="secret source",
        source_language="en",
        translated_text="secret target",
        target_language="en",
        translation_applied=False,
    )
    source = Path(tempfile.gettempdir()) / "voicebridge_source.txt"
    target = Path(tempfile.gettempdir()) / "voicebridge_target.txt"
    source.write_text("stale", encoding="utf-8")
    target.write_text("stale", encoding="utf-8")
    import sys

    if sys.platform == "darwin":
        monkeypatch.setattr(
            "voicebridge.ui.preview_window._run_appkit_preview",
            lambda item: item.translated_text,
        )
    else:
        monkeypatch.setattr("voicebridge.ui.preview_window._has_tkinter", lambda: False)
    assert confirm_preview(result) == "secret target"
    assert not source.exists()
    assert not target.exists()
