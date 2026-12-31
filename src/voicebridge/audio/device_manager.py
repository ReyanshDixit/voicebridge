from voicebridge.audio.capture import AudioCapture


def default_device() -> AudioCapture:
    return AudioCapture()


def probe_devices() -> list[dict]:
    capture = AudioCapture()
    try:
        return capture.list_devices()
    finally:
        capture.stop()
