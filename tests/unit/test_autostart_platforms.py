from pathlib import Path

from voicebridge.platform import autostart


def test_macos_autostart_roundtrip(tmp_path: Path, monkeypatch) -> None:
    plist = tmp_path / "com.voicebridge.assistant.plist"
    monkeypatch.setattr(autostart.sys, "platform", "darwin")
    monkeypatch.setattr(autostart, "macos_plist_path", lambda: plist)
    monkeypatch.setattr(autostart, "load_macos_agent", lambda path=None: True)
    monkeypatch.setattr(autostart, "unload_macos_agent", lambda path=None: True)
    autostart.set_launch_at_login(True)
    assert plist.is_file()
    assert "VoiceBridge" in plist.read_text(encoding="utf-8") or "voicebridge" in plist.read_text(
        encoding="utf-8"
    )
    assert autostart.launch_at_login_enabled() is True
    autostart.set_launch_at_login(False)
    assert not plist.exists()


def test_linux_launch_command() -> None:
    command = autostart._launch_command()
    assert command[-1] == "voicebridge"
