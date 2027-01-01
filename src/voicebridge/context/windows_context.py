from voicebridge.context.base import Context, ContextProvider
from voicebridge.focus.windows import foreground_window_info


class WindowsContextProvider(ContextProvider):
    def current(self) -> Context:
        try:
            app_name, title, _pid = foreground_window_info()
        except Exception:
            app_name, title = "", ""
        return Context(
            window_title=title,
            app_name=app_name or title,
        )
