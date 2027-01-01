import subprocess

from voicebridge.context.base import Context, ContextProvider


class MacOSContextProvider(ContextProvider):
    def current(self) -> Context:
        window = self._active_window()
        return Context(
            window_title=window,
            app_name=self._app_name(window),
        )

    def _active_window(self) -> str:
        script = (
            'tell application "System Events" to get name of first '
            "application process whose frontmost is true"
        )
        try:
            out = subprocess.check_output(
                ["osascript", "-e", script], timeout=1.5, stderr=subprocess.DEVNULL
            )
            return out.decode().strip()
        except Exception:
            return ""

    def _app_name(self, window: str) -> str:
        return window
