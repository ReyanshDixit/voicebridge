import subprocess
import time

import pyperclip
from pynput.keyboard import Controller, Key

from voicebridge.context.base import Context
from voicebridge.injection.base import TextInjector


class MacOSInjector(TextInjector):
    def __init__(self, paste_delay: float = 0.1) -> None:
        self.paste_delay = paste_delay
        self.keyboard = Controller()

    def inject(self, text: str, context: Context) -> None:
        original = pyperclip.paste()
        pyperclip.copy(text)
        time.sleep(self.paste_delay)
        self.keyboard.press(Key.cmd)
        self.keyboard.press("v")
        self.keyboard.release("v")
        self.keyboard.release(Key.cmd)
        time.sleep(0.05)
        if original:
            try:
                pyperclip.copy(original)
            except Exception:
                pass
