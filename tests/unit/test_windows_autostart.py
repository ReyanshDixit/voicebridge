import sys
from types import SimpleNamespace

from voicebridge.platform import autostart


def _fake_winreg() -> SimpleNamespace:
    values: dict[str, str] = {}

    def open_key(*args, **kwargs):
        return object()

    def set_value(key, name, reserved, kind, value) -> None:
        values[name] = value

    def delete_value(key, name) -> None:
        if name not in values:
            raise FileNotFoundError(name)
        del values[name]

    def query_value(key, name):
        if name not in values:
            raise OSError(name)
        return values[name], 1

    return SimpleNamespace(
        HKEY_CURRENT_USER=1,
        KEY_SET_VALUE=2,
        KEY_READ=3,
        REG_SZ=4,
        OpenKey=open_key,
        SetValueEx=set_value,
        DeleteValue=delete_value,
        QueryValueEx=query_value,
        CloseKey=lambda key: None,
    )


def test_windows_autostart_roundtrip(monkeypatch) -> None:
    registry = _fake_winreg()
    monkeypatch.setattr(autostart.sys, "platform", "win32")
    monkeypatch.setitem(sys.modules, "winreg", registry)
    autostart.set_launch_at_login(True)
    assert autostart.launch_at_login_enabled() is True
    autostart.set_launch_at_login(False)
    assert autostart.launch_at_login_enabled() is False


def test_windows_autostart_missing_winreg(monkeypatch) -> None:
    monkeypatch.setattr(autostart.sys, "platform", "win32")
    monkeypatch.setitem(sys.modules, "winreg", None)
    autostart.set_launch_at_login(True)
    assert autostart.launch_at_login_enabled() is False
