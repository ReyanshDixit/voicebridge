import contextlib
import time
from typing import Any

import pyperclip

from voicebridge.context.base import Context
from voicebridge.injection.base import TextInjector
from voicebridge.logging_setup import get_logger
from voicebridge.platform.detector import linux_wayland_blocks_desktop_apis

log = get_logger(__name__)

WAYLAND_INJECT_MESSAGE = (
    "Wayland sessions cannot inject text through X11 paste. "
    "Start an X11 session, or run with XWayland and DISPLAY set."
)


class LinuxInjector(TextInjector):
    def __init__(self, paste_delay: float = 0.1) -> None:
        self.paste_delay = paste_delay
        self.keyboard: Any = None
        self._key_ctrl: Any = None

    def _ensure_keyboard(self) -> None:
        if self.keyboard is not None:
            if self._key_ctrl is None:
                self._key_ctrl = "ctrl"
            return
        try:
            from pynput.keyboard import Controller, Key
        except Exception as exc:
            log.warning("linux_wayland_inject_unavailable", detail=WAYLAND_INJECT_MESSAGE)
            raise RuntimeError(WAYLAND_INJECT_MESSAGE) from exc
        self.keyboard = Controller()
        self._key_ctrl = Key.ctrl

    def inject(self, text: str, context: Context) -> None:
        if linux_wayland_blocks_desktop_apis():
            log.warning("linux_wayland_inject_unavailable", detail=WAYLAND_INJECT_MESSAGE)
            raise RuntimeError(WAYLAND_INJECT_MESSAGE)
        self._ensure_keyboard()
        original = pyperclip.paste()
        pyperclip.copy(text)
        time.sleep(self.paste_delay)
        self.keyboard.press(self._key_ctrl)
        self.keyboard.press("v")
        self.keyboard.release("v")
        self.keyboard.release(self._key_ctrl)
        time.sleep(0.05)
        if original:
            with contextlib.suppress(Exception):
                pyperclip.copy(original)
