import sys
from pathlib import Path

import pytest

from voicebridge.logging_setup import default_log_file
from voicebridge.platform.instance_lock import InstanceLock
from voicebridge.platform.settings_urls import PERMISSION_PANES, open_permission_pane
from voicebridge.settings.schema import Settings


def test_source_languages_are_normalized() -> None:
    settings = Settings(source_languages=["HI", "en", "hi", "auto"])
    assert settings.source_languages == ["hi", "en"]


def test_permission_panes_cover_required_macos_grants(monkeypatch) -> None:
    assert set(PERMISSION_PANES) == {"Microphone", "Accessibility", "Input Monitoring"}
    for urls in PERMISSION_PANES.values():
        assert all(url.startswith("x-apple.systempreferences:") for url in urls)
    monkeypatch.setattr("voicebridge.platform.settings_urls.sys.platform", "linux")
    assert open_permission_pane("Microphone") is False


def test_instance_lock_is_exclusive(tmp_path: Path) -> None:
    path = tmp_path / "voicebridge.lock"
    first = InstanceLock(path)
    second = InstanceLock(path)
    assert first.acquire() is True
    assert second.acquire() is False
    first.release()
    assert second.acquire() is True
    second.release()


def test_macos_log_path(monkeypatch) -> None:
    monkeypatch.setattr("voicebridge.logging_setup.sys.platform", "darwin")
    path = default_log_file()
    assert path.parent.name == "VoiceBridge"
    assert "Logs" in path.parts


def test_construct_ui_importable() -> None:
    from voicebridge.ui import macos_ui

    assert callable(macos_ui.construct_ui)
    assert macos_ui.CORNER_RADIUS == 28.0


def test_construct_ui_builds_real_windows() -> None:
    if sys.platform != "darwin":
        pytest.skip("AppKit windows require macOS")
    from voicebridge.ui.macos_ui import LivePartialPanel, construct_ui

    ui = construct_ui()
    assert ui["application"] is not None
    assert ui["panel"] is not None
    assert ui["menu"] is not None
    assert ui["settings"] is not None
    assert ui["permissions"] is not None
    panel = LivePartialPanel(language="hi")
    panel.show("नमस्ते")
    panel.close()
    ui["avatar"].set_partial("hello")
    from voicebridge.ui.avatar_state import AvatarState

    ui["avatar"].set_state(AvatarState.ON_IDLE)
    ui["avatar"].stop()


def test_show_settings_uses_appkit_on_darwin(monkeypatch) -> None:
    if sys.platform != "darwin":
        pytest.skip("AppKit settings require macOS")
    opened = {"value": False}

    def fake_show() -> None:
        opened["value"] = True

    monkeypatch.setattr("voicebridge.ui.macos_ui.show_macos_settings", fake_show)
    from voicebridge.ui.settings_window import show_settings

    show_settings()
    assert opened["value"] is True


def test_permission_dialog_uses_appkit_on_darwin(monkeypatch) -> None:
    if sys.platform != "darwin":
        pytest.skip("AppKit permission dialog requires macOS")
    shown = {"value": False}
    monkeypatch.setattr(
        "voicebridge.ui.macos_ui.show_permission_onboarding",
        lambda: shown.__setitem__("value", True),
    )
    from voicebridge.app import _show_permission_dialog

    _show_permission_dialog("missing")
    assert shown["value"] is True


def test_live_preview_and_confirm_preview_on_darwin(monkeypatch) -> None:
    if sys.platform != "darwin":
        pytest.skip("AppKit preview requires macOS")
    from voicebridge.core.pipeline import PipelineResult
    from voicebridge.ui.live_preview import LivePreview
    from voicebridge.ui.preview_window import confirm_preview

    preview = LivePreview(language="en")
    preview.start()
    preview.update("hello")
    preview.close()
    monkeypatch.setattr(
        "voicebridge.ui.macos_ui.confirm_macos_preview",
        lambda result: result.translated_text,
    )
    result = PipelineResult("namaste", "hi", "hello", "en", True)
    assert confirm_preview(result) == "hello"


def test_macos_context_provider_reads_frontmost_app() -> None:
    if sys.platform != "darwin":
        pytest.skip("macOS context provider requires AppKit")
    from voicebridge.context.macos_context import MacOSContextProvider

    context = MacOSContextProvider().current()
    assert isinstance(context.window_title, str)
    assert context.app_name == context.window_title


def test_tray_notify_on_darwin() -> None:
    if sys.platform != "darwin":
        pytest.skip("macOS tray path requires darwin")
    from voicebridge.ui.tray import TrayIcon

    tray = TrayIcon(lambda: None, lambda: None, lambda: None)
    tray.start()
    tray.notify("VoiceBridge", "permissions")
    tray.stop()
    assert tray._icon is None


@pytest.mark.parametrize("operation", ["shutdown", "finalize"])
def test_appkit_cleanup_uses_native_indexing(monkeypatch, operation) -> None:
    from types import SimpleNamespace

    from voicebridge.ui import macos_ui

    class NativeArray:
        def __init__(self, *items):
            self.items = items
            self.objectAtIndex_ = self.object_at_index

        def count(self):
            return len(self.items)

        def object_at_index(self, index):
            return self.items[index]

        def __iter__(self):
            raise TypeError("'NSWindow' object is not iterable")

    events = []
    view = SimpleNamespace(setTarget_=lambda target: events.append(("target", target)))
    content = SimpleNamespace(subviews=lambda: NativeArray(view))
    window = SimpleNamespace(
        contentView=lambda: content,
        orderOut_=lambda sender: events.append(("window", sender)),
    )
    app = SimpleNamespace(windows=lambda: NativeArray(window))
    timer = SimpleNamespace(invalidate=lambda: events.append(("timer", None)))
    status_item = object()
    status_bar = SimpleNamespace(removeStatusItem_=lambda item: events.append(("status", item)))
    appkit = SimpleNamespace(
        NSApplication=SimpleNamespace(sharedApplication=lambda: app),
        NSStatusBar=SimpleNamespace(systemStatusBar=lambda: status_bar),
    )
    foundation = SimpleNamespace(NSThread=SimpleNamespace(isMainThread=lambda: True))
    monkeypatch.setattr(macos_ui, "appkit_available", lambda: True)
    monkeypatch.setattr(macos_ui, "_load_appkit", lambda: (appkit, foundation))
    monkeypatch.setattr(macos_ui, "_TIMERS", [timer])
    monkeypatch.setattr(macos_ui, "_WINDOWS", [window])
    monkeypatch.setattr(macos_ui, "_STATUS_ITEMS", [status_item])
    monkeypatch.setattr(macos_ui, "_SHUTTING_DOWN", False)
    if operation == "shutdown":
        macos_ui.shutdown_appkit()
        assert events == [("timer", None), ("window", None), ("status", status_item)]
        assert macos_ui._TIMERS == macos_ui._STATUS_ITEMS == []
    else:
        macos_ui.finalize_appkit()
        assert events == [("target", None)]
        assert macos_ui._TIMERS == macos_ui._WINDOWS == macos_ui._STATUS_ITEMS == []
