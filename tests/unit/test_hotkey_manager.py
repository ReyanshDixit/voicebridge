import pytest

from voicebridge.hotkeys import manager
from voicebridge.hotkeys.manager import HotkeyError, HotkeyManager


def test_invalid_hotkey_raises_hotkey_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(mapping: object) -> object:
        raise ValueError("bad token <ctrl")

    monkeypatch.setattr(manager.keyboard, "GlobalHotKeys", boom)
    with pytest.raises(HotkeyError, match="invalid hotkey"):
        HotkeyManager("<ctrl>+<alt>+<space>", lambda: None).start()
