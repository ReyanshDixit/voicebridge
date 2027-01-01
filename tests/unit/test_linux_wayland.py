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
