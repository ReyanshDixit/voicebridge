import threading

from voicebridge.ui.dispatch import call_on_ui, drain_ui_queue
from voicebridge.ui.live_preview import LivePreview


def test_call_on_ui_from_main_thread() -> None:
    assert call_on_ui(lambda: 7) == 7


def test_call_on_ui_from_worker_thread() -> None:
    from voicebridge.ui.dispatch import set_ui_loop_active

    holder: dict[str, int] = {}
    set_ui_loop_active(True)

    def worker() -> None:
        holder["value"] = call_on_ui(lambda: 11, timeout=2.0)

    thread = threading.Thread(target=worker)
    thread.start()
    for _ in range(50):
        drain_ui_queue()
        if "value" in holder:
            break
        threading.Event().wait(0.02)
    thread.join(timeout=2.0)
    set_ui_loop_active(False)
    assert holder["value"] == 11


def test_live_preview_start_does_not_spawn_tk() -> None:
    import sys

    preview = LivePreview(language="en")
    if sys.platform == "darwin":
        preview._start_appkit = lambda: preview._ready.set()
        preview._refresh_appkit = lambda: None
        preview._close_appkit = lambda: None
        preview.start()
        preview.update("hello")
        preview.close()
        assert preview._thread is None
        assert preview.language == "en"
        assert preview._text == "hello"
        return
    preview.start()
    preview.update("hello")
    preview._text = "hello"
    preview.close()
    assert preview.language == "en"
    assert preview._text == "hello"
