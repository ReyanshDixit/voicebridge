from pathlib import Path

from voicebridge.logging_setup import default_log_file
from voicebridge.platform.instance_lock import InstanceLock
from voicebridge.platform.settings_urls import PERMISSION_PANES, open_permission_pane
from voicebridge.settings.schema import Settings


def test_source_languages_are_normalized() -> None:
    settings = Settings(source_languages=["HI", "en", "hi", "auto"])
    assert settings.source_languages == ["hi", "en"]


def test_permission_panes_cover_required_macos_grants(monkeypatch) -> None:
    assert set(PERMISSION_PANES) == {"Microphone", "Accessibility", "Input Monitoring"}
    monkeypatch.setattr("voicebridge.platform.settings_urls.sys.platform", "linux")
    assert open_permission_pane("Microphone") is False


def test_instance_lock_is_exclusive(tmp_path: Path) -> None:
    path = tmp_path / "voicebridge.lock"
    first = InstanceLock(path)
    second = InstanceLock(path)
    assert first.acquire() is True
    assert second.acquire() is False
    first.release()
    assert second.acquire() is True
    second.release()


def test_macos_log_path(monkeypatch) -> None:
    monkeypatch.setattr("voicebridge.logging_setup.sys.platform", "darwin")
    path = default_log_file()
    assert path.parent.name == "VoiceBridge"
    assert "Logs" in path.parts


def test_construct_ui_importable() -> None:
    from voicebridge.ui import macos_ui

    assert callable(macos_ui.construct_ui)
    assert macos_ui.CORNER_RADIUS == 28.0
