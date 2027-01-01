import os
import sys
from pathlib import Path
from typing import Any

from voicebridge.logging_setup import get_logger

log = get_logger(__name__)

APP_LABEL = "VoiceBridge"
MACOS_PLIST_NAME = "com.voicebridge.assistant.plist"
WINDOWS_RUN_VALUE = "VoiceBridge"
LINUX_DESKTOP_NAME = "voicebridge.desktop"


def _launch_command() -> list[str]:
    executable = sys.executable
    return [executable, "-m", "voicebridge"]


def macos_plist_path() -> Path:
    return Path.home() / "Library" / "LaunchAgents" / MACOS_PLIST_NAME


def linux_desktop_path() -> Path:
    return Path.home() / ".config" / "autostart" / LINUX_DESKTOP_NAME


def set_launch_at_login(enabled: bool) -> None:
    if sys.platform == "darwin":
        _set_macos(enabled)
        return
    if sys.platform.startswith("win"):
        _set_windows(enabled)
        return
    _set_linux(enabled)


def launch_at_login_enabled() -> bool:
    if sys.platform == "darwin":
        return macos_plist_path().is_file()
    if sys.platform.startswith("win"):
        return _windows_enabled()
    return linux_desktop_path().is_file()


def _set_macos(enabled: bool) -> None:
    path = macos_plist_path()
    if not enabled:
        if path.exists():
            path.unlink()
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    args = "".join(f"        <string>{part}</string>\n" for part in _launch_command())
    payload = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" '
        '"http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
        '<plist version="1.0">\n'
        "<dict>\n"
        "    <key>Label</key>\n"
        "    <string>com.voicebridge.assistant</string>\n"
        "    <key>ProgramArguments</key>\n"
        "    <array>\n"
        f"{args}"
        "    </array>\n"
        "    <key>RunAtLoad</key>\n"
        "    <true/>\n"
        "    <key>KeepAlive</key>\n"
        "    <false/>\n"
        "</dict>\n"
        "</plist>\n"
    )
    path.write_text(payload, encoding="utf-8")


def _set_windows(enabled: bool) -> None:
    try:
        import winreg
    except ImportError:
        log.warning("windows_autostart_unavailable")
        return
    registry: Any = winreg
    key = registry.OpenKey(
        registry.HKEY_CURRENT_USER,
        r"Software\Microsoft\Windows\CurrentVersion\Run",
        0,
        registry.KEY_SET_VALUE,
    )
    try:
        if enabled:
            command = " ".join(f'"{part}"' if " " in part else part for part in _launch_command())
            registry.SetValueEx(key, WINDOWS_RUN_VALUE, 0, registry.REG_SZ, command)
        else:
            try:
                registry.DeleteValue(key, WINDOWS_RUN_VALUE)
            except FileNotFoundError:
                return
    finally:
        registry.CloseKey(key)


def _windows_enabled() -> bool:
    try:
        import winreg
    except ImportError:
        return False
    registry: Any = winreg
    try:
        key = registry.OpenKey(
            registry.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Run",
            0,
            registry.KEY_READ,
        )
    except OSError:
        return False
    try:
        registry.QueryValueEx(key, WINDOWS_RUN_VALUE)
        return True
    except OSError:
        return False
    finally:
        registry.CloseKey(key)


def _set_linux(enabled: bool) -> None:
    path = linux_desktop_path()
    if not enabled:
        if path.exists():
            path.unlink()
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    command = " ".join(_launch_command())
    payload = (
        "[Desktop Entry]\n"
        "Type=Application\n"
        f"Name={APP_LABEL}\n"
        f"Exec={command}\n"
        "X-GNOME-Autostart-enabled=true\n"
        "Terminal=false\n"
    )
    path.write_text(payload, encoding="utf-8")
    os.chmod(path, 0o644)
