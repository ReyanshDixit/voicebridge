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
        if platform.machine() == "arm64":
            return Platform.MACOS_APPLE_SILICON
        return Platform.MACOS_INTEL
    if system.startswith("win"):
        return Platform.WINDOWS
    if system.startswith("linux"):
        return Platform.LINUX
    return Platform.UNSUPPORTED
