__all__ = ["TextInjector", "MacOSInjector", "WindowsInjector"]


def __getattr__(name: str):
    if name == "TextInjector":
        from voicebridge.injection.base import TextInjector

        return TextInjector
    if name == "MacOSInjector":
        from voicebridge.injection.macos_injector import MacOSInjector

        return MacOSInjector
    if name == "WindowsInjector":
        from voicebridge.injection.windows_injector import WindowsInjector

        return WindowsInjector
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
