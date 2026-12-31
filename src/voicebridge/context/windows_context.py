import pyperclip

from voicebridge.context.base import Context, ContextProvider


class WindowsContextProvider(ContextProvider):
    def current(self) -> Context:
        try:
            import pygetwindow as gw
            active = gw.getActiveWindow()
            title = active.title if active else ""
        except Exception:
            title = ""
        return Context(
            window_title=title,
            app_name=title,
            clipboard_text=self._clipboard_safe(),
        )

    def _clipboard_safe(self) -> str:
        try:
            return pyperclip.paste() or ""
        except Exception:
            return ""
