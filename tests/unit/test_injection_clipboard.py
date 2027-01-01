from voicebridge.context.base import Context
from voicebridge.injection.macos_injector import MacOSInjector
from voicebridge.injection.windows_injector import WindowsInjector


class FakeKeyboard:
    def __init__(self) -> None:
        self.events: list[tuple[str, object]] = []

    def press(self, key) -> None:
        self.events.append(("press", key))

    def release(self, key) -> None:
        self.events.append(("release", key))


def test_windows_clipboard_restore_happens_after_paste(monkeypatch) -> None:
    timeline: list[tuple[str, str | None]] = []
    clipboard = {"value": "original"}

    def paste() -> str:
        timeline.append(("paste", clipboard["value"]))
        return clipboard["value"]

    def copy(value: str) -> None:
        clipboard["value"] = value
        timeline.append(("copy", value))

    def sleep(seconds: float) -> None:
        timeline.append(("sleep", str(seconds)))

    monkeypatch.setattr("voicebridge.injection.windows_injector.pyperclip.paste", paste)
    monkeypatch.setattr("voicebridge.injection.windows_injector.pyperclip.copy", copy)
    monkeypatch.setattr("voicebridge.injection.windows_injector.time.sleep", sleep)
    injector = WindowsInjector(paste_delay=0.1)
    injector.keyboard = FakeKeyboard()
    injector.inject("hello", Context())
    copies = [item for item in timeline if item[0] == "copy"]
    sleeps = [item for item in timeline if item[0] == "sleep"]
    assert copies[0] == ("copy", "hello")
    assert sleeps[0] == ("sleep", "0.1")
    assert copies[-1] == ("copy", "original")
    paste_index = timeline.index(("copy", "hello"))
    restore_index = timeline.index(("copy", "original"))
    assert paste_index < restore_index
    assert any(item[0] == "sleep" for item in timeline[paste_index:restore_index])


def test_macos_clipboard_restore_happens_after_paste(monkeypatch) -> None:
    timeline: list[tuple[str, str | None]] = []
    clipboard = {"value": "original"}

    def paste() -> str:
        timeline.append(("paste", clipboard["value"]))
        return clipboard["value"]

    def copy(value: str) -> None:
        clipboard["value"] = value
        timeline.append(("copy", value))

    def sleep(seconds: float) -> None:
        timeline.append(("sleep", str(seconds)))

    monkeypatch.setattr("voicebridge.injection.macos_injector.pyperclip.paste", paste)
    monkeypatch.setattr("voicebridge.injection.macos_injector.pyperclip.copy", copy)
    monkeypatch.setattr("voicebridge.injection.macos_injector.time.sleep", sleep)
    monkeypatch.setattr(
        "voicebridge.injection.macos_injector.insert_into_focused_field",
        lambda _text: False,
    )
    injector = MacOSInjector(paste_delay=0.1)
    injector.keyboard = FakeKeyboard()
    injector.inject("hello", Context())
    paste_index = timeline.index(("copy", "hello"))
    restore_index = timeline.index(("copy", "original"))
    assert paste_index < restore_index
    assert ("sleep", "0.1") in timeline
