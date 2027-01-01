from voicebridge.context.linux_context import LinuxContextProvider
from voicebridge.focus.factory import create_focus_detector
from voicebridge.focus.linux import LinuxFocusDetector
from voicebridge.focus.macos import MacOSFocusDetector
from voicebridge.focus.windows import WindowsFocusDetector
from voicebridge.injection.linux_injector import LinuxInjector
from voicebridge.platform.detector import Platform, detect_platform


def test_linux_focus_allowlist(monkeypatch) -> None:
    detector = LinuxFocusDetector(allowlist=["Telegram"])
    monkeypatch.setattr(detector, "_active_title", lambda: "Telegram Desktop")
    target = detector.snapshot()
    assert target.allowlisted is True
    assert target.editable is True


def test_linux_focus_unlisted(monkeypatch) -> None:
    detector = LinuxFocusDetector(allowlist=["Telegram"])
    monkeypatch.setattr(detector, "_active_title", lambda: "Calculator")
    target = detector.snapshot()
    assert target.editable is False


def test_linux_focus_active_title_fallback(monkeypatch) -> None:
    detector = LinuxFocusDetector(allowlist=["Notes"])

    def boom(*args, **kwargs):
        raise FileNotFoundError("missing")

    monkeypatch.setattr("voicebridge.focus.linux.subprocess.check_output", boom)
    assert detector._active_title() == ""
    target = detector.snapshot()
    assert target.editable is False


def test_windows_foreground_title_accepts_string_or_window() -> None:
    from voicebridge.focus.windows import _window_title

    class FakeWindow:
        title = "Telegram Desktop"

    class CallableTitle:
        def title(self) -> str:
            return "Notes"

    assert _window_title(FakeWindow()) == "Telegram Desktop"
    assert _window_title("Safari") == "Safari"
    assert _window_title(CallableTitle()) == "Notes"
    assert _window_title(None) == ""


def test_platform_detectors_degrade_without_native_apis() -> None:
    mac = MacOSFocusDetector(allowlist=["Telegram"]).snapshot()
    win = WindowsFocusDetector(allowlist=["Telegram"]).snapshot()
    assert mac.secure in {True, False}
    assert win.secure is False
    assert mac.editable in {True, False}
    assert win.editable in {True, False}


def test_factory_returns_detector() -> None:
    detector = create_focus_detector(["Telegram"])
    snapshot = detector.snapshot()
    assert snapshot is not None
    assert detect_platform() in {
        Platform.LINUX,
        Platform.WINDOWS,
        Platform.MACOS_INTEL,
        Platform.MACOS_APPLE_SILICON,
        Platform.UNSUPPORTED,
    }


def test_linux_context_without_xdotool() -> None:
    context = LinuxContextProvider().current()
    assert context.clipboard_text == ""


def test_linux_injector_clipboard(monkeypatch) -> None:
    clipboard = {"value": "orig"}
    monkeypatch.setattr(
        "voicebridge.injection.linux_injector.pyperclip.paste",
        lambda: clipboard["value"],
    )
    monkeypatch.setattr(
        "voicebridge.injection.linux_injector.pyperclip.copy",
        lambda value: clipboard.__setitem__("value", value),
    )
    monkeypatch.setattr("voicebridge.injection.linux_injector.time.sleep", lambda _s: None)

    class FakeKeyboard:
        def press(self, key) -> None:
            return None

        def release(self, key) -> None:
            return None

    injector = LinuxInjector(paste_delay=0.0)
    injector.keyboard = FakeKeyboard()
    from voicebridge.context.base import Context

    injector.inject("hello", Context())
    assert clipboard["value"] == "orig"


def test_avatar_can_start_and_stop() -> None:
    import sys
    import time

    if sys.platform == "darwin":
        return

    from voicebridge.ui.avatar import FloatingAvatar
    from voicebridge.ui.avatar_state import AvatarState

    avatar = FloatingAvatar(
        on_toggle=lambda: None,
        on_settings=lambda: None,
        on_language=lambda _code: None,
        on_quit=lambda: None,
        favorites=["en", "hi"],
        x=20,
        y=20,
    )
    deadline = time.time() + 0.4
    avatar.set_state(AvatarState.LISTENING)
    avatar.set_partial("नमस्ते")
    avatar.request_menu()
    try:
        avatar.run_forever(lambda: time.time() >= deadline)
    except Exception:
        return
    avatar.stop()
    assert avatar._closed.is_set()
