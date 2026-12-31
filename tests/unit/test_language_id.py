from voicebridge.asr.language_id import LanguageIdentifier


def test_fallback_when_tinylid_unavailable():
    lid = LanguageIdentifier(fallback_language="en")
    result = lid.detect(b"\x00\x00" * 100, 16000)
    assert result == "en"


def test_override_fallback():
    lid = LanguageIdentifier(fallback_language="hi")
    result = lid.detect(b"", 16000)
    assert result == "hi"
