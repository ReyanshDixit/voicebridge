__all__ = ["TrayIcon", "confirm_preview", "show_settings", "FloatingAvatar"]


def __getattr__(name: str):
    if name == "TrayIcon":
        from voicebridge.ui.tray import TrayIcon

        return TrayIcon
    if name == "confirm_preview":
        from voicebridge.ui.preview_window import confirm_preview

        return confirm_preview
    if name == "show_settings":
        from voicebridge.ui.settings_window import show_settings

        return show_settings
    if name == "FloatingAvatar":
        from voicebridge.ui.avatar import FloatingAvatar

        return FloatingAvatar
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
