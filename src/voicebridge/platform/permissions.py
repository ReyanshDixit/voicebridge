import sys

from voicebridge.logging_setup import get_logger

log = get_logger(__name__)


def ensure_microphone() -> bool:
    try:
        import sounddevice as sd

        sd.query_devices()
        return True
    except Exception as exc:
        log.warning("microphone_check_failed", error=str(exc))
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
        from Quartz import CGPreflightListenEventAccess
    except ImportError:
        log.warning(
            "input_monitoring_check_unavailable",
            hint="Quartz.CGPreflightListenEventAccess unavailable",
        )
        return False
    try:
        return bool(CGPreflightListenEventAccess())
    except Exception as exc:
        log.warning("input_monitoring_check_failed", error=str(exc))
        return False


def ensure_all() -> dict[str, bool]:
    if sys.platform == "win32":
        return {
            "microphone": True,
            "accessibility": True,
            "input_monitoring": True,
        }
    return {
        "microphone": ensure_microphone(),
        "accessibility": ensure_accessibility(),
        "input_monitoring": ensure_input_monitoring(),
    }
