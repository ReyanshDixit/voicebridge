import os
import platform
import sys
from enum import Enum


class Platform(str, Enum):
    MACOS_INTEL = "macos_x86_64"
    MACOS_APPLE_SILICON = "macos_arm64"
    WINDOWS = "windows"
    LINUX = "linux"
    UNSUPPORTED = "unsupported"


def detect_platform() -> Platform:
    system = sys.platform
    if system == "darwin":
        machine = platform.machine().lower()
        if machine in {"arm64", "aarch64"}:
            return Platform.MACOS_APPLE_SILICON
        return Platform.MACOS_INTEL
    if system.startswith("win"):
        return Platform.WINDOWS
    if system.startswith("linux"):
        return Platform.LINUX
    return Platform.UNSUPPORTED


def linux_session_is_wayland() -> bool:
    if not sys.platform.startswith("linux"):
        return False
    session = os.environ.get("XDG_SESSION_TYPE", "").strip().lower()
    if session == "wayland":
        return True
    return bool(os.environ.get("WAYLAND_DISPLAY"))


def linux_has_x11_display() -> bool:
    return bool(os.environ.get("DISPLAY"))


def linux_wayland_blocks_desktop_apis() -> bool:
    return linux_session_is_wayland() and not linux_has_x11_display()
