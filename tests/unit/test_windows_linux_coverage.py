import sys
from types import SimpleNamespace

import pytest

from voicebridge.focus.linux import LinuxFocusDetector
from voicebridge.focus.windows import WindowsFocusDetector, _process_image_name, _window_title
from voicebridge.platform.detector import linux_session_is_wayland
from voicebridge.platform.instance_lock import pid_is_running
from voicebridge.ui.avatar import FloatingAvatar, RoundedButton, business_font


def test_detector_wayland_display_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("voicebridge.platform.detector.sys.platform", "linux")
    monkeypatch.delenv("XDG_SESSION_TYPE", raising=False)
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")
    assert linux_session_is_wayland() is True


def test_linux_wmctrl_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    detector = LinuxFocusDetector()

    def fake_output(command, **_kwargs):
        if command[0] == "xdotool" and command[-1] == "getwindowname":
            raise FileNotFoundError("xdotool")
        if command[0] == "xdotool":
            return "1\n"
        if command[0] == "wmctrl":
            return "0x1  0 42 host Editor Window\n"
        raise FileNotFoundError(command[0])

    monkeypatch.setattr("voicebridge.focus.linux.subprocess.check_output", fake_output)
    monkeypatch.setattr(
        "voicebridge.focus.linux.linux_wayland_blocks_desktop_apis",
        lambda: False,
    )
    assert detector._active_title() == "Editor Window"


def test_window_title_callable_error() -> None:
    class Boom:
        def title(self) -> str:
            raise RuntimeError("gone")

    assert _window_title(Boom()) == ""


def test_windows_uia_falls_back(monkeypatch: pytest.MonkeyPatch) -> None:
    detector = WindowsFocusDetector()
    monkeypatch.setitem(sys.modules, "uiautomation", None)

    fake_client = SimpleNamespace(
        CreateObject=lambda *_args, **_kwargs: SimpleNamespace(
            GetFocusedElement=lambda: "focused"
        )
    )
    fake_comtypes = SimpleNamespace(client=fake_client)
    monkeypatch.setitem(sys.modules, "comtypes", fake_comtypes)
    monkeypatch.setitem(sys.modules, "comtypes.client", fake_client)
    monkeypatch.setattr("voicebridge.focus.windows.ensure_uia_thread", lambda: None)
    assert detector._focused_control() == "focused"


def test_process_image_name_invalid_pid() -> None:
    assert _process_image_name(999_999_999) == ""


def test_pid_permission_and_oserror(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("voicebridge.platform.instance_lock.os.name", "posix")

    def raise_perm(_pid: int, _sig: int) -> None:
        raise PermissionError("denied")

    monkeypatch.setattr("voicebridge.platform.instance_lock.os.kill", raise_perm)
    assert pid_is_running(12) is True

    def raise_os(_pid: int, _sig: int) -> None:
        raise OSError("gone")

    monkeypatch.setattr("voicebridge.platform.instance_lock.os.kill", raise_os)
    assert pid_is_running(12) is False


def test_avatar_start_and_rounded_button() -> None:
    try:
        import tkinter as tk

        root = tk.Tk()
        root.withdraw()
    except Exception:
        pytest.skip("tkinter display is unavailable")
    clicked = {"value": False}
    button = RoundedButton(root, text="Save", command=lambda: clicked.__setitem__("value", True))
    button.pack()
    button.configure(text="Saved")
    button._on_click(None)
    button.destroy()
    root.destroy()
    assert clicked["value"] is True
    family, size = business_font(12)
    assert family
    assert size == 12
    avatar = FloatingAvatar(on_toggle=lambda: None, on_settings=lambda: None, x=10, y=10)
    avatar.stop()
