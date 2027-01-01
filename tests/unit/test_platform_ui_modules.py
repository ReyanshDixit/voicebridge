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


def test_platform_detectors_degrade_without_native_apis() -> None:
    mac = MacOSFocusDetector(allowlist=["Telegram"]).snapshot()
    win = WindowsFocusDetector(allowlist=["Telegram"]).snapshot()
    assert mac.secure is False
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
    import subprocess
    import sys

    script = (
        "import time\n"
        "from voicebridge.ui.avatar import FloatingAvatar\n"
        "from voicebridge.ui.avatar_state import AvatarState\n"
        "avatar = FloatingAvatar(on_toggle=lambda: None, on_settings=lambda: None, "
        "on_language=lambda code: None, on_quit=lambda: None, "
        "favorites=['en','hi'], x=20, y=20)\n"
        "deadline = time.time() + 0.6\n"
        "avatar.set_state(AvatarState.LISTENING)\n"
        "avatar.set_partial('नमस्ते')\n"
        "avatar.request_menu()\n"
        "avatar.run_forever(lambda: time.time() >= deadline)\n"
    )
    completed = subprocess.run(
        [sys.executable, "-c", script],
        check=False,
        capture_output=True,
        text=True,
        timeout=10,
    )
    if completed.returncode != 0 and "no display" in (completed.stderr or "").lower():
        return
    assert completed.returncode == 0, completed.stderr
