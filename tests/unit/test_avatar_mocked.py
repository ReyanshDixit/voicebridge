from types import SimpleNamespace

from voicebridge.ui.avatar import FloatingAvatar
from voicebridge.ui.avatar_state import AvatarState


class FakeWidget:
    def __init__(self, *args, **kwargs) -> None:
        self.args = args
        self.kwargs = kwargs
        self.bindings: dict[str, object] = {}

    def overrideredirect(self, value) -> None:
        return None

    def attributes(self, *args) -> None:
        return None

    def configure(self, **kwargs) -> None:
        return None

    def geometry(self, value) -> None:
        return None

    def place(self, **kwargs) -> None:
        return None

    def bind(self, event, callback) -> None:
        self.bindings[event] = callback

    def pack(self, **kwargs) -> None:
        return None

    def delete(self, *args) -> None:
        return None

    def create_oval(self, *args, **kwargs) -> None:
        return None

    def after(self, delay, callback=None) -> None:
        return None

    def destroy(self) -> None:
        return None

    def mainloop(self) -> None:
        return None

    def update_idletasks(self) -> None:
        return None

    def winfo_id(self) -> int:
        return 1


def test_avatar_methods_without_display(monkeypatch) -> None:
    import sys

    if sys.platform == "darwin":
        return
    import tkinter as tk

    monkeypatch.setattr(tk, "Toplevel", FakeWidget)
    monkeypatch.setattr(tk, "Canvas", FakeWidget)
    monkeypatch.setattr(tk, "Frame", FakeWidget)
    monkeypatch.setattr(tk, "Label", FakeWidget)
    monkeypatch.setattr("voicebridge.ui.avatar.RoundedButton", FakeWidget)
    events: list[str] = []
    avatar = FloatingAvatar(
        on_toggle=lambda: events.append("toggle"),
        on_settings=lambda: events.append("settings"),
        on_language=lambda code: events.append(code),
        on_quit=lambda: events.append("quit"),
        favorites=["en", "hi", "es"],
        x=12,
        y=18,
        on_move=lambda x, y: events.append(f"move:{x}:{y}"),
    )
    root = FakeWidget()
    canvas = FakeWidget()
    label = FakeWidget()
    avatar._root = root
    avatar._canvas = canvas
    avatar._partial_label = label
    avatar.set_state(AvatarState.LISTENING)
    avatar.set_partial("hello")
    avatar.set_favorites(["en", "hi"])
    avatar.request_menu()
    avatar.schedule(lambda: events.append("scheduled"))
    avatar._redraw()
    avatar._animate()
    avatar._on_press(SimpleNamespace(x_root=10, y_root=10))
    avatar._on_drag(SimpleNamespace(x_root=20, y_root=24))
    avatar._on_release(SimpleNamespace(x_root=20, y_root=24))
    avatar._on_press(SimpleNamespace(x_root=20, y_root=24))
    avatar._drag["moved"] = False
    avatar._toggle_menu()
    avatar._make_nonactivating(root)
    avatar._windows_noactivate(root)
    avatar._macos_noactivate(root)
    avatar._handle_toggle()
    avatar._handle_settings()
    avatar._handle_language("hi")
    avatar._handle_quit()
    avatar._close_menu()
    avatar.stop()
    assert "toggle" in events
    assert "settings" in events
    assert "hi" in events
    assert "quit" in events
    assert any(item.startswith("move:") for item in events)


def test_avatar_run_with_patched_tk(monkeypatch) -> None:
    import sys

    if sys.platform == "darwin":
        return
    import tkinter as tk

    monkeypatch.setattr(tk, "Tk", FakeWidget)
    monkeypatch.setattr(tk, "Canvas", FakeWidget)
    monkeypatch.setattr(tk, "Label", FakeWidget)
    monkeypatch.setattr(tk, "Toplevel", FakeWidget)
    monkeypatch.setattr(tk, "Frame", FakeWidget)
    monkeypatch.setattr("voicebridge.ui.avatar.RoundedButton", FakeWidget)
    avatar = FloatingAvatar(
        on_toggle=lambda: None,
        on_settings=lambda: None,
        on_language=lambda _code: None,
        on_quit=lambda: None,
        favorites=["en", "hi"],
    )
    avatar.request_menu()
    avatar.run_forever(lambda: True)
    avatar.stop()
    assert avatar._closed.is_set()
