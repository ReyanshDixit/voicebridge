import json
from pathlib import Path

from voicebridge.logging_setup import get_logger
from voicebridge.settings.schema import Settings

log = get_logger(__name__)


class SettingsStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> Settings:
        if not self.path.exists():
            return Settings()
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            hotkey = data.get("hotkey")
            if isinstance(hotkey, str) and ("++" in hotkey or hotkey.strip() == "space"):
                data["hotkey"] = "<ctrl>+<alt>+<space>"
            return Settings(**data)
        except Exception as exc:
            log.warning("settings_load_failed", error=str(exc), path=str(self.path))
            return Settings()

    def save(self, settings: Settings) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(
            json.dumps(settings.model_dump(), indent=2),
            encoding="utf-8",
        )
        tmp.replace(self.path)
