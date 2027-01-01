import sys
from unittest.mock import MagicMock

import pytest

for _name in (
    "sounddevice",
    "pynput",
    "pynput.keyboard",
    "pygetwindow",
    "pystray",
    "tkinter",
    "tkinter.ttk",
    "tkinter.messagebox",
):
    try:
        __import__(_name)
    except Exception:
        sys.modules[_name] = MagicMock()


@pytest.fixture
def default_settings():
    from voicebridge.settings.schema import Settings

    return Settings()


@pytest.fixture
def tmp_settings_path(tmp_path):
    return tmp_path / "settings.json"
