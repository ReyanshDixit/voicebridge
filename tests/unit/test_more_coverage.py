from voicebridge.audio.device_manager import default_device, probe_devices
from voicebridge.config import config_dir, data_dir, models_dir
from voicebridge.languages import asr_languages, lid_languages
from voicebridge.platform.detector import detect_platform
from voicebridge.translation import create_provider
from voicebridge.translation.argos_provider import ArgosProvider
from voicebridge.ui.live_preview import noop_partial


def test_config_dirs_exist() -> None:
    assert config_dir().name
    assert data_dir().name
    assert models_dir().exists()


def test_language_backend_helpers() -> None:
    assert "en" in asr_languages("auto")
    assert "hi" in lid_languages("auto")
    assert detect_platform() is not None
    noop_partial("x")


def test_translation_factories() -> None:
    provider = create_provider("argos")
    assert isinstance(provider, ArgosProvider)
    assert create_provider("api") is None
    nllb = create_provider("nllb")
    assert nllb is not None


def test_audio_device_helpers() -> None:
    capture = default_device()
    try:
        devices = probe_devices()
        assert isinstance(devices, list)
    finally:
        capture.stop()
