import threading
from typing import Any

from voicebridge.focus.base import FocusDetector, FocusTarget
from voicebridge.focus.gating import app_is_allowlisted, classify_editable
from voicebridge.logging_setup import get_logger

log = get_logger(__name__)
_UIA_THREAD = threading.local()
_COINIT_APARTMENTTHREADED = 0x2


def ensure_uia_thread() -> None:
    if getattr(_UIA_THREAD, "ready", False):
        return
    try:
        import ctypes

        windll = getattr(ctypes, "windll", None)
        if windll is not None:
            windll.ole32.CoInitializeEx(None, _COINIT_APARTMENTTHREADED)
    except Exception:
        pass
    try:
        import uiautomation as auto

        auto.InitializeUIAutomationInCurrentThread()
    except Exception:
        pass
    _UIA_THREAD.ready = True


def release_uia_thread() -> None:
    if not getattr(_UIA_THREAD, "ready", False):
        return
    try:
        import uiautomation as auto

        auto.UninitializeUIAutomationInCurrentThread()
    except Exception:
        pass
    try:
        import ctypes

        windll = getattr(ctypes, "windll", None)
        if windll is not None:
            windll.ole32.CoUninitialize()
    except Exception:
        pass
    _UIA_THREAD.ready = False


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


def _process_image_name(pid: int) -> str:
    if pid <= 0:
        return ""
    try:
        import ctypes
        from ctypes import wintypes

        windll = getattr(ctypes, "windll", None)
        if windll is None:
            return ""
        kernel32 = windll.kernel32
        handle = kernel32.OpenProcess(0x1000, False, int(pid))
        if not handle:
            return ""
        try:
            size = wintypes.DWORD(32768)
            buffer = ctypes.create_unicode_buffer(size.value)
            query = kernel32.QueryFullProcessImageNameW
            query.argtypes = [
                wintypes.HANDLE,
                wintypes.DWORD,
                wintypes.LPWSTR,
                ctypes.POINTER(wintypes.DWORD),
            ]
            query.restype = wintypes.BOOL
            if not query(handle, 0, buffer, ctypes.byref(size)):
                return ""
            path = buffer.value
        finally:
            kernel32.CloseHandle(handle)
        if not path:
            return ""
        return path.replace("/", "\\").rsplit("\\", 1)[-1]
    except Exception:
        return ""


def foreground_window_info() -> tuple[str, str, int]:
    title = ""
    pid = 0
    try:
        import ctypes

        windll = getattr(ctypes, "windll", None)
        if windll is None:
            raise RuntimeError("windows user32 is unavailable")
        user32 = windll.user32
        hwnd = user32.GetForegroundWindow()
        if hwnd:
            process_id = ctypes.c_ulong()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(process_id))
            pid = int(process_id.value)
            length = int(user32.GetWindowTextLengthW(hwnd))
            buffer = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buffer, length + 1)
            title = str(buffer.value or "")
    except Exception:
        title = ""
        pid = 0
    if not title:
        try:
            import pygetwindow as gw

            active = gw.getActiveWindow()
            title = _window_title(active)
        except Exception:
            title = title or ""
    app_name = _process_image_name(pid) or title
    return app_name, title, pid


class WindowsFocusDetector(FocusDetector):
    def __init__(self, allowlist: list[str] | None = None) -> None:
        self.allowlist = list(allowlist or [])

    def snapshot(self) -> FocusTarget:
        element = self._focused_control()
        app_name, window_title, pid = self._foreground()
        if element is None:
            allowlisted = app_is_allowlisted(app_name, self.allowlist) or app_is_allowlisted(
                window_title, self.allowlist
            )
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
        ensure_uia_thread()
        try:
            import uiautomation as auto

            return auto.GetFocusedControl()
        except Exception:
            pass
        uia = None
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
        finally:
            uia = None

    def _foreground(self) -> tuple[str, str, int]:
        return foreground_window_info()
