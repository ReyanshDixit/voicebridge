import contextlib
import time

import pyperclip

from voicebridge.context.base import Context
from voicebridge.injection.base import TextInjector


def _keyboard_backend():
    from pynput.keyboard import Controller, Key

    return Controller, Key


class WindowsInjector(TextInjector):
    def __init__(self, paste_delay: float = 0.1) -> None:
        self.paste_delay = paste_delay
        controller, _key = _keyboard_backend()
        self.keyboard = controller()

    def inject(self, text: str, context: Context) -> None:
        _controller, key = _keyboard_backend()
        original = pyperclip.paste()
        pyperclip.copy(text)
        time.sleep(self.paste_delay)
        self.keyboard.press(key.ctrl)
        self.keyboard.press("v")
        self.keyboard.release("v")
        self.keyboard.release(key.ctrl)
        time.sleep(0.05)
        if original:
            with contextlib.suppress(Exception):
                pyperclip.copy(original)
