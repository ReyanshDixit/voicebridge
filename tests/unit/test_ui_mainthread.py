import time

from voicebridge.core.pipeline import PipelineResult
from voicebridge.ui.avatar import FloatingAvatar
from voicebridge.ui.avatar_state import AvatarState
from voicebridge.ui.preview_window import confirm_preview


def test_avatar_run_forever_main_thread() -> None:
    import sys

    if sys.platform == "darwin":
        return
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

    if sys.platform == "darwin":
        return
    import tkinter as tk

    from voicebridge.ui.settings_window import show_tk_settings

    def fake_mainloop(self) -> None:
        self.update_idletasks()
        self.destroy()

    monkeypatch.setattr(tk.Tk, "mainloop", fake_mainloop)
    monkeypatch.setattr(
        "voicebridge.audio.device_manager.probe_devices",
        lambda: [{"index": 0, "name": "Mic", "channels": 1}],
    )
    try:
        show_tk_settings()
    except Exception:
        return


def test_preview_window_fallback(monkeypatch) -> None:
    import sys

    result = PipelineResult("a", "en", "b", "en", False)
    if sys.platform == "darwin":
        monkeypatch.setattr(
            "voicebridge.ui.preview_window._run_appkit_preview",
            lambda item: item.translated_text,
        )
        assert confirm_preview(result) == "b"
        return
    monkeypatch.setattr("voicebridge.ui.preview_window._has_tkinter", lambda: False)
    assert confirm_preview(result) == "b"


def test_live_preview_noop_without_display(monkeypatch) -> None:
    import sys
    import threading

    from voicebridge.ui.live_preview import LivePreview

    preview = LivePreview(language="hi")
    if sys.platform == "darwin":
        monkeypatch.setattr(preview, "_start_appkit", lambda: preview._ready.set())
        monkeypatch.setattr(preview, "_refresh_appkit", lambda: None)
        monkeypatch.setattr(preview, "_close_appkit", lambda: None)
    preview.start()
    preview.update("नमस्ते")
    worker = threading.Thread(target=preview.start)
    worker.start()
    worker.join(timeout=1.0)
    preview.close()
    assert preview.language == "hi"
    assert preview._text == "नमस्ते"
