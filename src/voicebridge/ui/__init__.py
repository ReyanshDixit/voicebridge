from voicebridge.ui.preview_window import confirm_preview
from voicebridge.ui.settings_window import show_settings

__all__ = ["TrayIcon", "confirm_preview", "show_settings"]


def __getattr__(name: str):
    if name == "TrayIcon":
        from voicebridge.ui.tray import TrayIcon

        return TrayIcon
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
