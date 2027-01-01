from typing import Any

from voicebridge.focus.base import FocusDetector, FocusTarget
from voicebridge.focus.gating import app_is_allowlisted, classify_editable
from voicebridge.logging_setup import get_logger

log = get_logger(__name__)

def _window_title(active: Any) -> str:
    if active is None:
        return ""
    if isinstance(active, str):
        return active
    raw = getattr(active, "title", "")
    if callable(raw):
        try:
            raw = raw()
        except Exception:
            return ""
    return str(raw or "")


EDITABLE_CONTROLS = {
    "EditControl",
    "DocumentControl",
    "Edit",
    "Document",
    "ComboBoxControl",
}


def inspect_uia_element(
    element: Any,
    app_name: str = "",
    window_title: str = "",
    pid: int = 0,
    allowlist: list[str] | None = None,
) -> FocusTarget:
    role = str(getattr(element, "ControlTypeName", "") or getattr(element, "ControlType", "") or "")
    name = str(getattr(element, "Name", "") or "")
    automation_id = str(getattr(element, "AutomationId", "") or "")
    secure = bool(getattr(element, "IsPassword", False))
    value_settable = False
    read_only = True
    try:
        pattern = None
        getter = getattr(element, "GetValuePattern", None)
        if callable(getter):
            pattern = getter()
        if pattern is not None:
            read_only = bool(getattr(pattern, "IsReadOnly", True))
            value_settable = not read_only
    except Exception:
        value_settable = False
    allowlisted = app_is_allowlisted(app_name, allowlist or [])
    editable = False
    if not secure:
        editable = classify_editable(
            role,
            editable_flag=role in EDITABLE_CONTROLS,
            value_settable=value_settable,
            allowlisted=allowlisted,
            focused_element_present=True,
        )
    element_id = automation_id or name or f"{role}:{pid}"
    return FocusTarget(
        editable=editable and not secure,
        secure=secure,
        app_name=app_name,
        window_title=window_title,
        role=role,
        element_id=element_id,
        has_insertion_point=editable and not secure,
        allowlisted=allowlisted,
        pid=pid,
    )


class WindowsFocusDetector(FocusDetector):
    def __init__(self, allowlist: list[str] | None = None) -> None:
        self.allowlist = list(allowlist or [])

    def snapshot(self) -> FocusTarget:
        element = self._focused_control()
        app_name, window_title, pid = self._foreground()
        if element is None:
            allowlisted = app_is_allowlisted(app_name, self.allowlist)
            return FocusTarget(
                editable=allowlisted,
                app_name=app_name,
                window_title=window_title,
                allowlisted=allowlisted,
                pid=pid,
                element_id=f"app:{pid}:{app_name}",
            )
        return inspect_uia_element(
            element,
            app_name=app_name,
            window_title=window_title,
            pid=pid,
            allowlist=self.allowlist,
        )

    def _focused_control(self) -> Any:
        try:
            import uiautomation as auto

            return auto.GetFocusedControl()
        except Exception:
            pass
        try:
            import comtypes.client

            uia = comtypes.client.CreateObject(
                "{ff48dba4-60ef-4201-aa87-54103eef594e}",
                interface=None,
            )
            return uia.GetFocusedElement()
        except Exception as exc:
            log.warning("windows_uia_unavailable", error=str(exc))
            return None

    def _foreground(self) -> tuple[str, str, int]:
        try:
            import pygetwindow as gw

            active = gw.getActiveWindow()
            title = _window_title(active)
            return title, title, 0
        except Exception:
            return "", "", 0
