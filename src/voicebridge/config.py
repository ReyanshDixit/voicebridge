from pathlib import Path

from platformdirs import user_config_dir, user_data_dir

from voicebridge.settings.schema import Settings
from voicebridge.settings.store import SettingsStore

APP_NAME = "voicebridge"


def config_dir() -> Path:
    return Path(user_config_dir(APP_NAME))


def data_dir() -> Path:
    return Path(user_data_dir(APP_NAME))


def models_dir() -> Path:
    d = data_dir() / "models"
    d.mkdir(parents=True, exist_ok=True)
    return d


def load_settings() -> Settings:
    store = SettingsStore(config_dir() / "settings.json")
    return store.load()


def save_settings(settings: Settings) -> None:
    store = SettingsStore(config_dir() / "settings.json")
    store.save(settings)
