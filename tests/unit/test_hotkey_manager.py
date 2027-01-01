import pytest

from voicebridge.hotkeys import manager
from voicebridge.hotkeys.manager import HotkeyError, HotkeyManager


def test_invalid_hotkey_raises_hotkey_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(mapping: object) -> object:
        raise ValueError("bad token <ctrl")

    monkeypatch.setattr(
        manager,
        "load_keyboard",
        lambda: type("K", (), {"GlobalHotKeys": staticmethod(boom)})(),
    )
    with pytest.raises(HotkeyError, match="invalid hotkey"):
        HotkeyManager("<ctrl>+<alt>+<space>", lambda: None).start()
