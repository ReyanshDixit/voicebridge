from voicebridge.context.macos_context import MacOSContextProvider
from voicebridge.context.windows_context import WindowsContextProvider


def test_windows_context_does_not_read_clipboard(monkeypatch) -> None:
    monkeypatch.setattr(
        "voicebridge.context.windows_context.WindowsContextProvider.current",
        WindowsContextProvider.current,
    )

    class FakeWindow:
        title = "Editor"

    monkeypatch.setattr(
        "voicebridge.context.windows_context.foreground_window_info",
        lambda: ("Editor", "Editor", 1),
    )
    context = WindowsContextProvider().current()
    assert context.clipboard_text == ""
    assert context.window_title == "Editor"


def test_macos_context_does_not_read_clipboard(monkeypatch) -> None:
    monkeypatch.setattr(
        MacOSContextProvider,
        "_active_window",
        lambda self: "Notes",
    )
    context = MacOSContextProvider().current()
    assert context.clipboard_text == ""
    assert context.window_title == "Notes"
