import threading
import weakref
from types import SimpleNamespace
from unittest.mock import patch

from voicebridge.ui.live_preview import LivePreview


def test_preview_releases_widgets_on_owner_thread() -> None:
    events: list[tuple[str, int]] = []
    widgets = []

    class Root:
        def __init__(self) -> None:
            events.append(("created", threading.get_ident()))
            widgets.append(weakref.ref(self))

        def noop(self, *args, **kwargs):
            pass

        title = geometry = attributes = noop

        def after(self, delay, callback, *args):
            self.pending = (callback, args)

        def mainloop(self):
            assert preview._closed.wait(2)
            callback, args = self.pending
            del self.pending
            callback(*args)

        def quit(self):
            pass

        def destroy(self):
            events.append(("destroyed", threading.get_ident()))

    class Label:
        def __init__(self, root, **kwargs):
            self.master = root
            widgets.append(weakref.ref(self))

        def pack(self, **kwargs):
            pass

    preview = LivePreview()
    tk = SimpleNamespace(Tk=Root, Label=Label, TclError=RuntimeError)
    with (
        patch.dict("sys.modules", {"tkinter": tk}),
        patch("voicebridge.ui.fonts.apply_script_font", lambda *args, **kwargs: None),
        patch("voicebridge.ui.live_preview.sys", SimpleNamespace(platform="win32")),
    ):
        preview.start()
        thread = preview._thread
        assert thread is not None
        preview.close()
        assert not thread.is_alive()
        assert events == [(action, thread.ident) for action in ("created", "destroyed")]
        assert all(ref() is None for ref in widgets)
