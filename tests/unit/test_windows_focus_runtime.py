from types import SimpleNamespace

import pytest

from voicebridge.context.windows_context import WindowsContextProvider
from voicebridge.focus.windows import (
    WindowsFocusDetector,
    _process_image_name,
    foreground_window_info,
    inspect_uia_element,
)


def test_inspect_uia_value_pattern_error() -> None:
    def boom() -> object:
        raise RuntimeError("pattern unavailable")

    element = SimpleNamespace(
        ControlTypeName="EditControl",
        Name="Body",
        AutomationId="",
        IsPassword=False,
        GetValuePattern=boom,
    )
    target = inspect_uia_element(element, app_name="notepad.exe", window_title="Untitled", pid=12)
    assert target.editable is True
    assert target.pid == 12


def test_windows_snapshot_without_control(monkeypatch: pytest.MonkeyPatch) -> None:
    detector = WindowsFocusDetector(allowlist=["Notepad"])
    monkeypatch.setattr(detector, "_focused_control", lambda: None)
    monkeypatch.setattr(detector, "_foreground", lambda: ("notepad.exe", "Untitled - Notepad", 44))
    target = detector.snapshot()
    assert target.allowlisted is True
    assert target.editable is True
    assert target.pid == 44


def test_windows_snapshot_with_edit_control(monkeypatch: pytest.MonkeyPatch) -> None:
    element = SimpleNamespace(
        ControlTypeName="EditControl",
        Name="Text Editor",
        AutomationId="15",
        IsPassword=False,
        GetValuePattern=lambda: SimpleNamespace(IsReadOnly=False),
    )
    detector = WindowsFocusDetector()
    monkeypatch.setattr(detector, "_focused_control", lambda: element)
    monkeypatch.setattr(detector, "_foreground", lambda: ("notepad.exe", "Untitled - Notepad", 9))
    target = detector.snapshot()
    assert target.editable is True
    assert target.secure is False


def test_windows_context_uses_foreground(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "voicebridge.context.windows_context.foreground_window_info",
        lambda: ("notepad.exe", "Untitled - Notepad", 3),
    )
    context = WindowsContextProvider().current()
    assert context.app_name == "notepad.exe"
    assert context.window_title == "Untitled - Notepad"
    assert context.clipboard_text == ""


def test_windows_context_handles_foreground_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom() -> tuple[str, str, int]:
        raise RuntimeError("no desktop")

    monkeypatch.setattr("voicebridge.context.windows_context.foreground_window_info", boom)
    context = WindowsContextProvider().current()
    assert context.window_title == ""
    assert context.app_name == ""


def test_foreground_helpers_do_not_crash() -> None:
    app_name, title, pid = foreground_window_info()
    assert isinstance(app_name, str)
    assert isinstance(title, str)
    assert isinstance(pid, int)
    assert _process_image_name(0) == ""
    assert _process_image_name(-1) == ""
