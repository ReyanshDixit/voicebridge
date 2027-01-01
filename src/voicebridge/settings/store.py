import json
import os
import stat
import subprocess
from pathlib import Path

from voicebridge.logging_setup import get_logger
from voicebridge.settings.schema import Settings

log = get_logger(__name__)


def restrict_private_path(path: Path) -> None:
    if os.name == "nt":
        _restrict_windows_acl(path)
        return
    mode = 0o700 if path.is_dir() else 0o600
    os.chmod(path, mode)


def _restrict_windows_acl(path: Path) -> None:
    user = os.environ.get("USERNAME") or os.environ.get("USER") or ""
    if not user:
        return
    subprocess.run(
        [
            "icacls",
            str(path),
            "/inheritance:r",
            "/grant:r",
            f"{user}:(OI)(CI)M" if path.is_dir() else f"{user}:(M)",
        ],
        check=False,
        capture_output=True,
        text=True,
    )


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
        restrict_private_path(self.path.parent)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(
            json.dumps(settings.model_dump(), indent=2),
            encoding="utf-8",
        )
        restrict_private_path(tmp)
        tmp.replace(self.path)
        restrict_private_path(self.path)
        if os.name != "nt":
            current = stat.S_IMODE(self.path.stat().st_mode)
            if current & 0o077:
                os.chmod(self.path, 0o600)
