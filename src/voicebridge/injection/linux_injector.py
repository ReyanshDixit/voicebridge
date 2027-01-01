import contextlib
import time

import pyperclip
from pynput.keyboard import Controller, Key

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
        self.keyboard = Controller()

    def inject(self, text: str, context: Context) -> None:
        if linux_wayland_blocks_desktop_apis():
            log.warning("linux_wayland_inject_unavailable", detail=WAYLAND_INJECT_MESSAGE)
            raise RuntimeError(WAYLAND_INJECT_MESSAGE)
        original = pyperclip.paste()
        pyperclip.copy(text)
        time.sleep(self.paste_delay)
        self.keyboard.press(Key.ctrl)
        self.keyboard.press("v")
        self.keyboard.release("v")
        self.keyboard.release(Key.ctrl)
        time.sleep(0.05)
        if original:
            with contextlib.suppress(Exception):
                pyperclip.copy(original)
