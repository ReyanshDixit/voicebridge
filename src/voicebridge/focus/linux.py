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
        try:
            output = subprocess.check_output(
                ["xdotool", "getactivewindow", "getwindowname"],
                timeout=0.4,
                stderr=subprocess.DEVNULL,
                text=True,
            )
            title = output.strip()
            if title:
                return title
        except Exception:
            pass
        return self._wmctrl_active_title()

    def _active_window_id(self) -> int:
        try:
            output = subprocess.check_output(
                ["xdotool", "getactivewindow"],
                timeout=0.4,
                stderr=subprocess.DEVNULL,
                text=True,
            )
            return int(output.strip(), 0)
        except Exception:
            pass
        try:
            output = subprocess.check_output(
                ["xprop", "-root", "_NET_ACTIVE_WINDOW"],
                timeout=0.4,
                stderr=subprocess.DEVNULL,
                text=True,
            )
            token = output.strip().split()[-1]
            return int(token, 16)
        except Exception:
            return 0

    def _wmctrl_active_title(self) -> str:
        active = self._active_window_id()
        if not active:
            return ""
        try:
            output = subprocess.check_output(
                ["wmctrl", "-lp"],
                timeout=0.4,
                stderr=subprocess.DEVNULL,
                text=True,
            )
        except Exception:
            return ""
        for line in output.splitlines():
            parts = line.split(None, 4)
            if len(parts) < 5:
                continue
            try:
                window_id = int(parts[0], 16)
            except ValueError:
                continue
            if window_id == active:
                return parts[4].strip()
        return ""

    def _looks_like_text_entry(self, title: str) -> bool:
        lowered = title.lower()
        markers = ("telegram", "whatsapp", "slack", "discord", "notes", "editor")
        return any(marker in lowered for marker in markers)
