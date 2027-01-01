import os
import sys
from unittest.mock import MagicMock

import pytest

if os.environ.get("COVERAGE_PROCESS_START"):
    import coverage

    coverage.process_startup()

for _name in ("sounddevice", "pynput", "pynput.keyboard", "pygetwindow", "pystray"):
    try:
        __import__(_name)
    except Exception:
        sys.modules[_name] = MagicMock()


@pytest.fixture(autouse=True)
def disable_live_preview(monkeypatch, request):
    if "orchestrator" not in request.node.nodeid:
        return
    monkeypatch.setattr(
        "voicebridge.core.orchestrator.LivePreview.start",
        lambda self: None,
    )
    monkeypatch.setattr(
        "voicebridge.core.orchestrator.LivePreview.update",
        lambda self, text: None,
    )
    monkeypatch.setattr(
        "voicebridge.core.orchestrator.LivePreview.close",
        lambda self: None,
    )


@pytest.fixture
def default_settings():
    from voicebridge.settings.schema import Settings

    return Settings()


@pytest.fixture
def tmp_settings_path(tmp_path):
    return tmp_path / "settings.json"
