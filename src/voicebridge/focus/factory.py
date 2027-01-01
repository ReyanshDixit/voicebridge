from voicebridge.focus.base import FocusDetector
from voicebridge.focus.linux import LinuxFocusDetector
from voicebridge.focus.macos import MacOSFocusDetector
from voicebridge.focus.windows import WindowsFocusDetector
from voicebridge.platform.detector import Platform, detect_platform


def create_focus_detector(allowlist: list[str] | None = None) -> FocusDetector:
    platform = detect_platform()
    names = list(allowlist or [])
    if platform in (Platform.MACOS_INTEL, Platform.MACOS_APPLE_SILICON):
        return MacOSFocusDetector(allowlist=names)
    if platform is Platform.WINDOWS:
        return WindowsFocusDetector(allowlist=names)
    return LinuxFocusDetector(allowlist=names)
