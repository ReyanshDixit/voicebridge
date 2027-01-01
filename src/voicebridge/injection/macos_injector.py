import contextlib
import time
from typing import Any

import pyperclip

from voicebridge.context.base import Context
from voicebridge.injection.base import TextInjector
from voicebridge.logging_setup import get_logger

log = get_logger(__name__)

SECURE_MARKERS = {"AXSecureTextField", "AXSecureTextFieldSubrole"}


def _ax_value(element: Any, attribute: str, ax_copy: Any) -> Any:
    try:
        result = ax_copy(element, attribute, None)
    except Exception:
        return None
    if isinstance(result, tuple) and len(result) == 2:
        error, value = result
        if error:
            return None
        return value
    return result


def _range_bounds(selected: Any) -> tuple[int, int] | None:
    if selected is None:
        return None
    try:
        return int(selected.location), int(selected.length)
    except Exception:
        pass
    if isinstance(selected, tuple) and len(selected) == 2:
        try:
            return int(selected[0]), int(selected[1])
        except (TypeError, ValueError):
            return None
    return None


def insert_into_focused_field(text: str) -> bool:
    try:
        from ApplicationServices import (
            AXUIElementCopyAttributeValue,
            AXUIElementCreateSystemWide,
            AXUIElementSetAttributeValue,
        )
    except Exception as exc:
        log.warning("macos_ax_insert_unavailable", error=str(exc))
        return False
    try:
        system = AXUIElementCreateSystemWide()
        focused = _ax_value(system, "AXFocusedUIElement", AXUIElementCopyAttributeValue)
        if focused is None:
            return False
        role = str(_ax_value(focused, "AXRole", AXUIElementCopyAttributeValue) or "")
        subrole = str(_ax_value(focused, "AXSubrole", AXUIElementCopyAttributeValue) or "")
        if (
            role in SECURE_MARKERS
            or subrole in SECURE_MARKERS
            or "secure" in role.lower()
            or "secure" in subrole.lower()
        ):
            log.info("injection_skipped_secure_field")
            return False
        current = _ax_value(focused, "AXValue", AXUIElementCopyAttributeValue)
        current_text = "" if current is None else str(current)
        bounds = _range_bounds(
            _ax_value(focused, "AXSelectedTextRange", AXUIElementCopyAttributeValue)
        )
        if bounds is None:
            next_value = current_text + text
        else:
            start, length = bounds
            start = max(0, min(start, len(current_text)))
            end = max(start, min(start + max(length, 0), len(current_text)))
            next_value = current_text[:start] + text + current_text[end:]
        error = AXUIElementSetAttributeValue(focused, "AXValue", next_value)
        if isinstance(error, tuple):
            error = error[0]
        return int(error or 0) == 0
    except Exception as exc:
        log.warning("macos_ax_insert_failed", error=str(exc))
        return False


def _keyboard_backend():
    from pynput.keyboard import Controller, Key

    return Controller, Key


class MacOSInjector(TextInjector):
    def __init__(self, paste_delay: float = 0.1) -> None:
        self.paste_delay = paste_delay
        controller, _key = _keyboard_backend()
        self.keyboard = controller()

    def inject(self, text: str, context: Context) -> None:
        if insert_into_focused_field(text):
            return
        self._paste(text)

    def _paste(self, text: str) -> None:
        _controller, key = _keyboard_backend()
        original = pyperclip.paste()
        pyperclip.copy(text)
        time.sleep(self.paste_delay)
        self.keyboard.press(key.cmd)
        self.keyboard.press("v")
        self.keyboard.release("v")
        self.keyboard.release(key.cmd)
        time.sleep(0.05)
        if original:
            with contextlib.suppress(Exception):
                pyperclip.copy(original)
