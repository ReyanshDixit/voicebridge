import subprocess

from voicebridge.focus.base import FocusDetector, FocusTarget
from voicebridge.focus.gating import app_is_allowlisted
from voicebridge.logging_setup import get_logger
from voicebridge.platform.detector import linux_wayland_blocks_desktop_apis

log = get_logger(__name__)

WAYLAND_FOCUS_MESSAGE = (
    "Wayland sessions cannot expose the focused window to VoiceBridge. "
    "Start an X11 session, or run with XWayland and DISPLAY set."
)


class LinuxFocusDetector(FocusDetector):
    def __init__(self, allowlist: list[str] | None = None) -> None:
        self.allowlist = list(allowlist or [])

    def snapshot(self) -> FocusTarget:
        if linux_wayland_blocks_desktop_apis():
            log.warning("linux_wayland_focus_unavailable", detail=WAYLAND_FOCUS_MESSAGE)
            return FocusTarget(
                editable=False,
                secure=False,
                app_name="",
                window_title=WAYLAND_FOCUS_MESSAGE,
                role="WaylandUnsupported",
                element_id="wayland",
                has_insertion_point=False,
                allowlisted=False,
            )
        title = self._active_title()
        allowlisted = app_is_allowlisted(title, self.allowlist)
        editable = allowlisted or self._looks_like_text_entry(title)
        return FocusTarget(
            editable=editable,
            secure=False,
            app_name=title,
            window_title=title,
            role="LinuxWindow",
            element_id=title,
            has_insertion_point=editable,
            allowlisted=allowlisted,
        )

    def _active_title(self) -> str:
        for command in (
            ["xdotool", "getactivewindow", "getwindowname"],
            ["wmctrl", "-lp"],
        ):
            try:
                output = subprocess.check_output(
                    command,
                    timeout=0.4,
                    stderr=subprocess.DEVNULL,
                    text=True,
                )
            except Exception:
                continue
            if command[0] == "xdotool":
                return output.strip()
        return ""

    def _looks_like_text_entry(self, title: str) -> bool:
        lowered = title.lower()
        markers = ("telegram", "whatsapp", "slack", "discord", "notes", "editor")
        return any(marker in lowered for marker in markers)
