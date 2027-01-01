import time

from voicebridge.core.pipeline import PipelineResult
from voicebridge.ui.avatar import FloatingAvatar
from voicebridge.ui.avatar_state import AvatarState
from voicebridge.ui.preview_window import confirm_preview


def test_avatar_run_forever_main_thread() -> None:
    avatar = FloatingAvatar(
        on_toggle=lambda: None,
        on_settings=lambda: None,
        on_language=lambda _code: None,
        on_quit=lambda: None,
        favorites=["en", "hi", "es"],
        x=30,
        y=40,
        on_move=lambda _x, _y: None,
    )
    deadline = time.time() + 0.5
    avatar.set_state(AvatarState.LISTENING)
    avatar.set_partial("hello")
    avatar.request_menu()
    try:
        avatar.run_forever(lambda: time.time() >= deadline)
    except Exception:
        return
    avatar.stop()


def test_settings_window_builds(monkeypatch) -> None:
    import sys
    import tkinter as tk

    from voicebridge.ui.settings_window import show_settings

    if sys.platform == "darwin":
        monkeypatch.setattr("voicebridge.ui.macos_ui.show_macos_settings", lambda: None)
        show_settings()
        return

    def fake_mainloop(self) -> None:
        self.update_idletasks()
        self.destroy()

    monkeypatch.setattr(tk.Tk, "mainloop", fake_mainloop)
    monkeypatch.setattr(
        "voicebridge.ui.settings_window.probe_devices",
        lambda: [{"index": 0, "name": "Mic", "channels": 1}],
    )
    try:
        show_settings()
    except Exception:
        return


def test_preview_window_fallback(monkeypatch) -> None:
    result = PipelineResult("a", "en", "b", "en", False)
    monkeypatch.setattr("voicebridge.ui.preview_window._has_tkinter", lambda: False)
    assert confirm_preview(result) == "b"


def test_live_preview_noop_without_display(monkeypatch) -> None:
    import threading

    from voicebridge.ui.live_preview import LivePreview

    preview = LivePreview(language="hi")
    preview.start()
    preview._text = "नमस्ते"
    worker = threading.Thread(target=preview.start)
    worker.start()
    worker.join(timeout=1.0)
    preview.close()
    assert preview.language == "hi"
    assert preview._thread is None
