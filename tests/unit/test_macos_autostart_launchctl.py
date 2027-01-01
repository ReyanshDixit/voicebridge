import sys
from pathlib import Path

import pytest

from voicebridge.platform import autostart

pytestmark = pytest.mark.skipif(sys.platform != "darwin", reason="launchctl tests run on macOS")


def test_launchagent_load_and_unload(tmp_path: Path, monkeypatch) -> None:
    plist = tmp_path / "com.voicebridge.assistant.plist"
    monkeypatch.setattr(autostart, "macos_plist_path", lambda: plist)
    monkeypatch.setattr(autostart, "_launch_command", lambda: ["/usr/bin/true"])
    autostart.unload_macos_agent(plist)
    autostart.set_launch_at_login(True)
    assert plist.is_file()
    assert autostart.macos_agent_loaded() is True
    autostart.set_launch_at_login(False)
    assert not plist.exists()
    assert autostart.macos_agent_loaded() is False
