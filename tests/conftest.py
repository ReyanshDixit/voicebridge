import pytest

from voicebridge.settings.schema import Settings


@pytest.fixture
def default_settings():
    return Settings()


@pytest.fixture
def tmp_settings_path(tmp_path):
    return tmp_path / "settings.json"
