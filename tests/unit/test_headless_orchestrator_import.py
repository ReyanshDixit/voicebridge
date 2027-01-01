import os
import subprocess
import sys
from pathlib import Path


def test_orchestrator_imports_with_gui_backends_blocked() -> None:
    root = Path(__file__).resolve().parents[2]
    env = os.environ.copy()
    env["PYTHONPATH"] = str(root / "src")
    env.pop("DISPLAY", None)
    script = """
import sys

BLOCKED = (
    "sounddevice",
    "pynput",
    "pygetwindow",
    "pystray",
    "tkinter",
)

class Blocker:
    def find_spec(self, name, path, target=None):
        if name in BLOCKED or name.startswith("pynput.") or name.startswith("tkinter."):
            raise ImportError(f"blocked import: {name}")
        return None

sys.meta_path.insert(0, Blocker())
import voicebridge.core.orchestrator as orchestrator
assert "sounddevice" not in sys.modules
assert "pynput" not in sys.modules
assert "tkinter" not in sys.modules
assert orchestrator.Orchestrator is not None
print("headless-orchestrator-import-ok")
"""
    result = subprocess.run(
        [sys.executable, "-c", script],
        check=False,
        capture_output=True,
        text=True,
        env=env,
        cwd=str(root),
    )
    assert result.returncode == 0, result.stderr
    assert "headless-orchestrator-import-ok" in result.stdout
