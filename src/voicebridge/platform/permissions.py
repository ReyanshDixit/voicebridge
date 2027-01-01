import sys
from dataclasses import dataclass

from voicebridge.logging_setup import get_logger

log = get_logger(__name__)

AV_AUTH_AUTHORIZED = 3
IOHID_REQUEST_LISTEN = 1
IOHID_ACCESS_GRANTED = 0


@dataclass(frozen=True)
class PermissionStatus:
    name: str
    granted: bool
    instructions: str


def ensure_microphone() -> bool:
    if sys.platform == "darwin":
        return _macos_microphone_authorized()
    try:
        import sounddevice as sd

        sd.query_devices()
        return True
    except Exception as exc:
        log.warning("microphone_check_failed", error=str(exc))
        return False


def _macos_microphone_authorized() -> bool:
    try:
        from AVFoundation import AVCaptureDevice, AVMediaTypeAudio

        status = int(AVCaptureDevice.authorizationStatusForMediaType_(AVMediaTypeAudio))
        return status == AV_AUTH_AUTHORIZED
    except Exception as exc:
        log.warning("microphone_authorization_unavailable", error=str(exc))
        return False


def ensure_accessibility() -> bool:
    if sys.platform != "darwin":
        return True
    try:
        from ApplicationServices import AXIsProcessTrusted

        return bool(AXIsProcessTrusted())
    except Exception:
        log.warning(
            "accessibility_check_unavailable",
            hint="Grant Accessibility in System Settings",
        )
        return False


def ensure_input_monitoring() -> bool:
    if sys.platform != "darwin":
        return True
    try:
        import ctypes
        import ctypes.util

        lib_path = ctypes.util.find_library("IOKit")
        if lib_path:
            iokit = ctypes.cdll.LoadLibrary(lib_path)
            iokit.IOHIDCheckAccess.restype = ctypes.c_uint32
            iokit.IOHIDCheckAccess.argtypes = [ctypes.c_uint32]
            return int(iokit.IOHIDCheckAccess(IOHID_REQUEST_LISTEN)) == IOHID_ACCESS_GRANTED
    except Exception as exc:
        log.warning("input_monitoring_iokit_unavailable", error=str(exc))
    try:
        from Quartz import CGPreflightListenEventAccess

        return bool(CGPreflightListenEventAccess())
    except Exception:
        log.warning(
            "input_monitoring_check_unavailable",
            hint="Grant Input Monitoring in System Settings",
        )
        return False


def macos_permission_report() -> list[PermissionStatus]:
    microphone = PermissionStatus(
        name="Microphone",
        granted=ensure_microphone(),
        instructions=(
            "Open System Settings > Privacy & Security > Microphone and enable "
            "VoiceBridge or the terminal running it."
        ),
    )
    accessibility = PermissionStatus(
        name="Accessibility",
        granted=ensure_accessibility(),
        instructions=(
            "Open System Settings > Privacy & Security > Accessibility and enable "
            "VoiceBridge or the terminal running it, then restart the app."
        ),
    )
    input_monitoring = PermissionStatus(
        name="Input Monitoring",
        granted=ensure_input_monitoring(),
        instructions=(
            "Open System Settings > Privacy & Security > Input Monitoring and enable "
            "VoiceBridge or the terminal running it so the global hotkey works."
        ),
    )
    return [microphone, accessibility, input_monitoring]


def missing_permission_message(statuses: list[PermissionStatus]) -> str:
    missing = [status for status in statuses if not status.granted]
    if not missing:
        return ""
    lines = ["VoiceBridge needs these macOS permissions:"]
    for status in missing:
        lines.append(f"- {status.name}: {status.instructions}")
    return "\n".join(lines)
