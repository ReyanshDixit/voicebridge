import subprocess
import sys

from voicebridge.logging_setup import get_logger

log = get_logger(__name__)

PERMISSION_PANES = {
    "Microphone": (
        "x-apple.systempreferences:com.apple.settings.PrivacySecurity.extension?Privacy_Microphone",
        "x-apple.systempreferences:com.apple.preference.security?Privacy_Microphone",
    ),
    "Accessibility": (
        "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility",
        "x-apple.systempreferences:com.apple.settings.PrivacySecurity.extension?Privacy_Accessibility",
    ),
    "Input Monitoring": (
        "x-apple.systempreferences:com.apple.settings.PrivacySecurity.extension?Privacy_ListenEvent",
        "x-apple.systempreferences:com.apple.preference.security?Privacy_ListenEvent",
    ),
}


def permission_pane_urls(name: str) -> tuple[str, ...]:
    return PERMISSION_PANES.get(name, ())


def open_permission_pane(name: str) -> bool:
    urls = permission_pane_urls(name)
    if not urls or sys.platform != "darwin":
        return False
    for url in urls:
        try:
            completed = subprocess.run(
                ["open", url],
                check=False,
                capture_output=True,
                text=True,
            )
        except OSError as exc:
            log.warning("permission_pane_open_failed", pane=name, error=str(exc))
            continue
        if completed.returncode == 0:
            return True
    log.warning("permission_pane_unavailable", pane=name)
    return False
