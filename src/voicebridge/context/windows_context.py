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
        )
