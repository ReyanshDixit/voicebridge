import json
from pathlib import Path

from voicebridge.settings.schema import Settings
from voicebridge.settings.store import SettingsStore


def test_invalid_hotkey_migrated_on_construct() -> None:
    assert Settings(hotkey="++space").hotkey == "<ctrl>+<alt>+space"


def test_invalid_hotkey_migrated_on_load(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"hotkey": "++space"}), encoding="utf-8")
    assert SettingsStore(path).load().hotkey == "<ctrl>+<alt>+space"


def test_valid_hotkey_preserved() -> None:
    assert Settings(hotkey="<ctrl>+space").hotkey == "<ctrl>+space"
