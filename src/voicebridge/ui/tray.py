import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from voicebridge.logging_setup import get_logger

log = get_logger(__name__)


class TrayIcon:
    def __init__(
        self,
        on_trigger: Callable[[], None],
        on_settings: Callable[[], None],
        on_quit: Callable[[], None],
        icon_path: Path | None = None,
    ) -> None:
        self.on_trigger = on_trigger
        self.on_settings = on_settings
        self.on_quit = on_quit
        self.icon_path = icon_path
        self._icon: Any = None

    def _image(self) -> Any:
        from PIL import Image, ImageDraw

        if self.icon_path and self.icon_path.exists():
            return Image.open(self.icon_path)
        img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        draw.ellipse((8, 8, 56, 56), fill=(45, 55, 72, 255))
        draw.rectangle((28, 18, 36, 40), fill=(255, 255, 255, 255))
        draw.ellipse((24, 36, 40, 50), fill=(255, 255, 255, 255))
        return img

    def _fallback(self) -> Any:
        return self._image()

    def _menu(self) -> Any:
        import pystray

        return pystray.Menu(
            pystray.MenuItem("Trigger", lambda: self.on_trigger()),
            pystray.MenuItem("Settings", lambda: self.on_settings()),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Quit", lambda: self.on_quit()),
        )

    def start(self) -> None:
        if sys.platform == "darwin":
            return
        if self._icon is not None:
            return
        import pystray

        self._icon = pystray.Icon("voicebridge", self._image(), "VoiceBridge", self._menu())
        self._icon.run_detached()

    def notify(self, title: str, message: str) -> None:
        if sys.platform == "darwin":
            log.info("macos_tray_notify", title=title, detail=message)
            return
        if self._icon is None:
            return
        try:
            self._icon.notify(message, title)
        except Exception as exc:
            log.warning("tray_notify_failed", error=str(exc))

    def stop(self) -> None:
        if self._icon is None:
            return
        self._icon.stop()
        self._icon = None
