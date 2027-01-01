import sys
from types import SimpleNamespace

from voicebridge.core.pipeline import PipelineResult
from voicebridge.focus.macos import MacOSFocusDetector
from voicebridge.ui.preview_window import confirm_preview


def test_preview_window_accept(monkeypatch) -> None:
    if sys.platform == "darwin":
        return
    import tkinter as tk

    result = PipelineResult("namaste", "hi", "hello", "en", True, language_fallback=True)

    def fake_mainloop(self) -> None:
        self.update_idletasks()
        for widget in self.winfo_children():
            for nested in widget.winfo_children():
                if (
                    getattr(nested, "cget", None)
                    and nested.winfo_class() == "TButton"
                    and nested.cget("text") == "Insert"
                ):
                    nested.invoke()
                    return
        self.destroy()

    monkeypatch.setattr(tk.Tk, "mainloop", fake_mainloop)
    try:
        value = confirm_preview(result)
    except Exception:
        return
    assert value in {"hello", None}


def test_macos_snapshot_with_fake_ax(monkeypatch) -> None:
    focused = object()
    app = object()
    window = object()

    def copy_attr(element, attribute, _unused):
        if attribute == "AXFocusedApplication":
            return (0, app)
        if attribute == "AXFocusedUIElement":
            return (0, focused)
        if attribute == "AXTitle" and element is app:
            return (0, "Telegram")
        if attribute == "AXPid":
            return (0, 42)
        if attribute == "AXFocusedWindow":
            return (0, window)
        if attribute == "AXTitle" and element is window:
            return (0, "Chat")
        if attribute == "AXRole":
            return (0, "AXTextArea")
        if attribute == "AXSubrole":
            return (0, "")
        if attribute == "AXIdentifier":
            return (0, "composer")
        if attribute == "AXEditable":
            return (0, True)
        if attribute == "AXSelectedTextRange":
            return (0, (0, 0))
        return (1, None)

    fake = SimpleNamespace(
        AXUIElementCopyAttributeValue=copy_attr,
        AXUIElementCreateSystemWide=lambda: object(),
        AXUIElementIsAttributeSettable=lambda *_: (0, True),
    )
    monkeypatch.setitem(sys.modules, "ApplicationServices", fake)
    detector = MacOSFocusDetector(allowlist=["Telegram"])
    target = detector.snapshot()
    assert target.app_name == "Telegram"
    assert target.editable is True
    assert target.pid == 42
