import voicebridge.audio as audio
import voicebridge.injection as injection
from voicebridge.audio.capture import sounddevice_backend
from voicebridge.hotkeys.manager import load_keyboard


def test_audio_package_lazy_exports() -> None:
    assert audio.AudioCapture is not None
    assert audio.VoiceActivityDetector is not None
    try:
        _ = audio.missing_export
    except AttributeError:
        missing = True
    else:
        missing = False
    assert missing is True


def test_injection_package_lazy_exports() -> None:
    assert injection.TextInjector is not None
    assert injection.MacOSInjector is not None
    assert injection.WindowsInjector is not None
    try:
        _ = injection.missing_export
    except AttributeError:
        missing = True
    else:
        missing = False
    assert missing is True


def test_backend_loaders_are_cached() -> None:
    first = sounddevice_backend()
    second = sounddevice_backend()
    assert first is second
    keys = load_keyboard()
    assert load_keyboard() is keys
