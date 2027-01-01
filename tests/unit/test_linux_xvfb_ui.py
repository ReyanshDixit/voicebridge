import os
import sys
import time

import pytest

from voicebridge.ui.avatar import CORNER_RADIUS, FloatingAvatar, business_font
from voicebridge.ui.avatar_state import AvatarState
from voicebridge.ui.settings_window import show_tk_settings

pytestmark = pytest.mark.skipif(
    sys.platform.startswith("linux") and not os.environ.get("DISPLAY"),
    reason="Linux UI tests need Xvfb or another X11 display",
)


def test_avatar_and_settings_render_on_display() -> None:
    try:
        import tkinter as tk

        probe = tk.Tk()
        probe.withdraw()
        probe.destroy()
    except Exception:
        pytest.skip("tkinter display is unavailable")

    avatar = FloatingAvatar(
        on_toggle=lambda: None,
        on_settings=lambda: None,
        on_language=lambda _code: None,
        on_quit=lambda: None,
        favorites=["en", "hi"],
        x=24,
        y=24,
    )
    avatar.set_state(AvatarState.ON_IDLE)
    deadline = time.time() + 0.8
    avatar.request_menu()
    avatar.run_forever(lambda: time.time() >= deadline)
    avatar.stop()
    assert CORNER_RADIUS == 28
    family, _size = business_font()
    assert family
    assert "italic" not in family.lower()

    seen = {"saved": False}

    def on_ready(root, save) -> None:
        root.update()
        seen["saved"] = True
        root.destroy()

    show_tk_settings(on_ready=on_ready)
    assert seen["saved"] is True
