import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "darwin", reason="darwin runtime path")


def test_darwin_runtime_path_does_not_import_tkinter() -> None:
    root = Path(__file__).resolve().parents[2]
    script = """
import sys
import voicebridge.app as app
import voicebridge.ui.preview_window as preview
import voicebridge.ui.live_preview as live
import voicebridge.ui.tray as tray
import voicebridge.ui.settings_window as settings
import voicebridge.ui.macos_ui as macos_ui
from voicebridge.core.pipeline import PipelineResult

assert "tkinter" not in sys.modules
assert preview._has_tkinter() is False
live.LivePreview(language="en")
tray.TrayIcon(lambda: None, lambda: None, lambda: None).start()
assert "tkinter" not in sys.modules
assert "pystray" not in sys.modules
result = PipelineResult("namaste", "hi", "hello", "en", True)
assert result.translated_text == "hello"
print("darwin-no-tk")
"""
    completed = subprocess.run(
        [sys.executable, "-c", script],
        check=False,
        capture_output=True,
        text=True,
        cwd=root,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "darwin-no-tk" in completed.stdout
    assert "tkinter" not in completed.stdout
