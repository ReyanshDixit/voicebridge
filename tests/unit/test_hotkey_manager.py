from types import SimpleNamespace

import pytest

from voicebridge.hotkeys import manager
from voicebridge.hotkeys.manager import HotkeyError, HotkeyManager


class FakeListener:
    def __init__(self, mapping: object) -> None:
        self.mapping = mapping
        self.started = False
        self.stopped = False

    def start(self) -> None:
        self.started = True

    def stop(self) -> None:
        self.stopped = True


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


def test_start_registers_listener_once(monkeypatch: pytest.MonkeyPatch) -> None:
    created: list[FakeListener] = []

    def factory(mapping: object) -> FakeListener:
        listener = FakeListener(mapping)
        created.append(listener)
        return listener

    monkeypatch.setattr(manager, "load_keyboard", lambda: SimpleNamespace(GlobalHotKeys=factory))
    hotkeys = HotkeyManager("<ctrl>+<alt>+v", lambda: None)
    hotkeys.start()
    hotkeys.start()
    assert len(created) == 1
    assert created[0].started is True
    hotkeys.stop()
    assert created[0].stopped is True
    hotkeys.stop()


def test_hotkey_callback_runs_and_errors_are_logged(monkeypatch: pytest.MonkeyPatch) -> None:
    from structlog.testing import capture_logs

    events: list[str] = []

    def factory(mapping: object) -> FakeListener:
        return FakeListener(mapping)

    monkeypatch.setattr(manager, "load_keyboard", lambda: SimpleNamespace(GlobalHotKeys=factory))
    hotkeys = HotkeyManager("<ctrl>+<shift>+v", lambda: events.append("hit"))
    hotkeys.start()
    hotkeys._on_hotkey()
    assert events == ["hit"]

    def boom() -> None:
        raise RuntimeError("callback failed")

    failing = HotkeyManager("<ctrl>+<shift>+v", boom)
    with capture_logs() as logs:
        failing._on_hotkey()
    assert any(
        item.get("event") == "hotkey_callback_error" and item.get("error") == "callback failed"
        for item in logs
    )
    hotkeys.stop()
