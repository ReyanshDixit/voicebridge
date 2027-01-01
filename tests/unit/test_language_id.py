from voicebridge.asr.language_id import LanguageDetection, LanguageIdentifier
from voicebridge.asr.tinyasr_engine import ASRError


def test_fallback_when_tinylid_unavailable(monkeypatch):
    def boom():
        raise ASRError("missing")

    monkeypatch.setattr("voicebridge.asr.language_id._import_tinyasr", boom)
    lid = LanguageIdentifier(fallback_language="en")
    result = lid.detect(b"\x00\x00" * 100, 16000)
    assert isinstance(result, LanguageDetection)
    assert result.language == "en"
    assert result.fallback is True
    assert result.reason == "tinylid_unavailable"


def test_override_fallback(monkeypatch):
    def boom():
        raise ASRError("missing")

    monkeypatch.setattr("voicebridge.asr.language_id._import_tinyasr", boom)
    lid = LanguageIdentifier(fallback_language="hi")
    result = lid.detect(b"", 16000)
    assert result.language == "hi"
    assert result.fallback is True
