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
