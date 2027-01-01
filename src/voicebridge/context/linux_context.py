import subprocess

from voicebridge.context.base import Context, ContextProvider


class LinuxContextProvider(ContextProvider):
    def current(self) -> Context:
        title = ""
        try:
            title = subprocess.check_output(
                ["xdotool", "getactivewindow", "getwindowname"],
                timeout=0.5,
                stderr=subprocess.DEVNULL,
                text=True,
            ).strip()
        except Exception:
            title = ""
        return Context(window_title=title, app_name=title)
