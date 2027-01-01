from voicebridge.settings.schema import Settings
from voicebridge.settings.store import SettingsStore


def test_settings_roundtrip(tmp_path):
    store = SettingsStore(tmp_path / "settings.json")
    original = Settings(target_language="hi", auto_inject=True)
    store.save(original)
    loaded = store.load()
    assert loaded.target_language == "hi"
    assert loaded.auto_inject is True


def test_settings_defaults_when_missing(tmp_path):
    store = SettingsStore(tmp_path / "missing.json")
    loaded = store.load()
    assert loaded.target_language == "en"
    assert loaded.preview_enabled is False
    assert loaded.auto_inject is True
    assert loaded.enabled is False
    assert loaded.favorite_languages
