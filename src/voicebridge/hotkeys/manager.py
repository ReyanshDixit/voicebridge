from collections.abc import Callable

from pynput import keyboard

from voicebridge.logging_setup import get_logger

log = get_logger(__name__)


class HotkeyError(RuntimeError):
    pass


class HotkeyManager:
    def __init__(self, hotkey: str, callback: Callable[[], None]) -> None:
        self.hotkey = hotkey
        self.callback = callback
        self._listener: keyboard.GlobalHotKeys | None = None

    def start(self) -> None:
        if self._listener is not None:
            return
        try:
            self._listener = keyboard.GlobalHotKeys({self.hotkey: self._on_hotkey})
        except ValueError as exc:
            raise HotkeyError(
                f"invalid hotkey {self.hotkey!r}: {exc}. "
                "Wrap special keys in <>, for example <ctrl>+<alt>+<space>."
            ) from exc
        self._listener.start()
        log.info("hotkey_registered", hotkey=self.hotkey)

    def stop(self) -> None:
        if self._listener is None:
            return
        self._listener.stop()
        self._listener = None

    def _on_hotkey(self) -> None:
        try:
            self.callback()
        except Exception as exc:
            log.error("hotkey_callback_error", error=str(exc))
