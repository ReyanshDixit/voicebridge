__all__ = ["AudioCapture", "VoiceActivityDetector"]


def __getattr__(name: str):
    if name == "AudioCapture":
        from voicebridge.audio.capture import AudioCapture

        return AudioCapture
    if name == "VoiceActivityDetector":
        from voicebridge.audio.vad import VoiceActivityDetector

        return VoiceActivityDetector
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
