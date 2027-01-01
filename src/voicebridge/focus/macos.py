from collections.abc import Callable
from typing import Any

from voicebridge.focus.base import FocusDetector, FocusTarget
from voicebridge.focus.gating import app_is_allowlisted, classify_editable
from voicebridge.logging_setup import get_logger

log = get_logger(__name__)

EDITABLE_ROLES = {"AXTextField", "AXTextArea", "AXComboBox", "AXSearchField"}
SECURE_MARKERS = {"AXSecureTextField", "AXSecureTextFieldSubrole"}


def _copy_attr(element: Any, attribute: str, ax_copy: Callable[..., Any]) -> Any:
    try:
        result = ax_copy(element, attribute, None)
    except Exception:
        return None
    if isinstance(result, tuple) and len(result) == 2:
        error, value = result
        if error:
            return None
        return value
    return result


def _as_str(value: Any) -> str:
    if value is None:
        return ""
    return str(value)


def inspect_ax_element(
    element: Any,
    ax_copy: Callable[..., Any],
    ax_settable: Callable[..., Any] | None = None,
    app_name: str = "",
    window_title: str = "",
    pid: int = 0,
    allowlist: list[str] | None = None,
) -> FocusTarget:
    role = _as_str(_copy_attr(element, "AXRole", ax_copy))
    subrole = _as_str(_copy_attr(element, "AXSubrole", ax_copy))
    identifier = _as_str(_copy_attr(element, "AXIdentifier", ax_copy))
    title = _as_str(_copy_attr(element, "AXTitle", ax_copy))
    editable_attr = _copy_attr(element, "AXEditable", ax_copy)
    selected_range = _copy_attr(element, "AXSelectedTextRange", ax_copy)
    insertion = _copy_attr(element, "AXInsertionPointLineNumber", ax_copy)
    value_settable = False
    if ax_settable is not None:
        try:
            settable_result = ax_settable(element, "AXValue", None)
            if isinstance(settable_result, tuple) and len(settable_result) == 2:
                error, flag = settable_result
                value_settable = (not error) and bool(flag)
            else:
                value_settable = bool(settable_result)
        except Exception:
            value_settable = False
    secure = (
        role in SECURE_MARKERS
        or subrole in SECURE_MARKERS
        or "secure" in role.lower()
        or "secure" in subrole.lower()
    )
    allowlisted = app_is_allowlisted(app_name, allowlist or [])
    has_insertion = insertion is not None or selected_range is not None
    editable = False
    if not secure:
        editable = classify_editable(
            role or subrole,
            editable_flag=bool(editable_attr),
            value_settable=value_settable,
            has_insertion_point=insertion is not None,
            has_selected_range=selected_range is not None,
            allowlisted=allowlisted,
            focused_element_present=element is not None,
        )
    element_id = identifier or title or f"{role}:{subrole}:{pid}"
    return FocusTarget(
        editable=editable and not secure,
        secure=secure,
        app_name=app_name,
        window_title=window_title,
        role=role or subrole,
        element_id=element_id,
        has_insertion_point=has_insertion,
        allowlisted=allowlisted,
        pid=pid,
    )


class MacOSFocusDetector(FocusDetector):
    def __init__(self, allowlist: list[str] | None = None) -> None:
        self.allowlist = list(allowlist or [])

    def snapshot(self) -> FocusTarget:
        try:
            from ApplicationServices import (
                AXUIElementCopyAttributeValue,
                AXUIElementCreateSystemWide,
                AXUIElementIsAttributeSettable,
            )
        except Exception as exc:
            log.warning("macos_ax_unavailable", error=str(exc))
            return FocusTarget()
        try:
            system = AXUIElementCreateSystemWide()
            focused_app = _copy_attr(system, "AXFocusedApplication", AXUIElementCopyAttributeValue)
            focused = _copy_attr(system, "AXFocusedUIElement", AXUIElementCopyAttributeValue)
            app_name = ""
            window_title = ""
            pid = 0
            if focused_app is not None:
                app_name = _as_str(
                    _copy_attr(focused_app, "AXTitle", AXUIElementCopyAttributeValue)
                )
                pid_value = _copy_attr(focused_app, "AXPid", AXUIElementCopyAttributeValue)
                try:
                    pid = int(pid_value or 0)
                except (TypeError, ValueError):
                    pid = 0
                window = _copy_attr(focused_app, "AXFocusedWindow", AXUIElementCopyAttributeValue)
                if window is not None:
                    window_title = _as_str(
                        _copy_attr(window, "AXTitle", AXUIElementCopyAttributeValue)
                    )
            if focused is None:
                allowlisted = app_is_allowlisted(app_name, self.allowlist)
                return FocusTarget(
                    editable=allowlisted,
                    secure=False,
                    app_name=app_name,
                    window_title=window_title,
                    allowlisted=allowlisted,
                    pid=pid,
                    element_id=f"app:{pid}:{app_name}",
                )
            return inspect_ax_element(
                focused,
                AXUIElementCopyAttributeValue,
                AXUIElementIsAttributeSettable,
                app_name=app_name,
                window_title=window_title,
                pid=pid,
                allowlist=self.allowlist,
            )
        except Exception as exc:
            log.warning("macos_focus_snapshot_failed", error=str(exc))
            return FocusTarget()
