import pytest

from voicebridge.context.base import Context
from voicebridge.focus.linux import WAYLAND_FOCUS_MESSAGE, LinuxFocusDetector
from voicebridge.injection.linux_injector import WAYLAND_INJECT_MESSAGE, LinuxInjector


def test_linux_focus_degrades_on_wayland(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "voicebridge.focus.linux.linux_wayland_blocks_desktop_apis",
        lambda: True,
    )
    target = LinuxFocusDetector(allowlist=["Telegram"]).snapshot()
    assert target.editable is False
    assert target.role == "WaylandUnsupported"
    assert WAYLAND_FOCUS_MESSAGE in target.window_title


def test_linux_injector_degrades_on_wayland(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "voicebridge.injection.linux_injector.linux_wayland_blocks_desktop_apis",
        lambda: True,
    )
    injector = LinuxInjector(paste_delay=0.0)
    with pytest.raises(RuntimeError, match="Wayland"):
        injector.inject("hello", Context())
    assert "X11" in WAYLAND_INJECT_MESSAGE


def test_linux_startup_path_survives_pure_wayland(monkeypatch: pytest.MonkeyPatch) -> None:
    from voicebridge.app import _build_injector
    from voicebridge.platform.detector import Platform

    monkeypatch.setattr("voicebridge.app.detect_platform", lambda: Platform.LINUX)
    monkeypatch.setattr("voicebridge.platform.detector.sys.platform", "linux")
    monkeypatch.delenv("DISPLAY", raising=False)
    monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")

    injector = _build_injector()
    assert isinstance(injector, LinuxInjector)
    with pytest.raises(RuntimeError, match="Wayland"):
        injector.inject("hello", Context())


def test_pure_wayland_refuses_desktop_operations_before_touching_input(monkeypatch) -> None:
    monkeypatch.setattr("voicebridge.platform.detector.sys.platform", "linux")
    monkeypatch.delenv("DISPLAY", raising=False)
    monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")

    def unexpected(*args, **kwargs):
        pytest.fail("pure Wayland must not access X11 input APIs")

    monkeypatch.setattr("voicebridge.focus.linux.subprocess.check_output", unexpected)
    monkeypatch.setattr("voicebridge.injection.linux_injector.pyperclip.copy", unexpected)
    monkeypatch.setattr(LinuxInjector, "_ensure_keyboard", unexpected)
    assert not LinuxFocusDetector().snapshot().editable
    with pytest.raises(RuntimeError, match="Wayland"):
        LinuxInjector().inject("private test text", Context())
