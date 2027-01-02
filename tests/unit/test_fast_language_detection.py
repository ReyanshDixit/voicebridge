from types import SimpleNamespace

from voicebridge.asr.language_id import LanguageDetection, LanguageIdentifier
from voicebridge.core.pipeline import Pipeline
from voicebridge.languages import (
    contains_devanagari,
    fast_text_language,
    looks_like_hinglish,
    pick_allowed_language,
)


class FailingLID:
    def detect(self, pcm, sample_rate):
        raise AssertionError("model LID should not run")


class StubASR:
    def transcribe(self, pcm, sample_rate):
        return "नमस्ते"


class RecordingTranslator:
    def __init__(self):
        self.calls = []

    def translate(self, text, source, target):
        self.calls.append((text, source, target))
        return "hello"


def test_devanagari_and_hinglish_helpers() -> None:
    assert contains_devanagari("नमस्ते दुनिया") is True
    assert contains_devanagari("hello world") is False
    assert looks_like_hinglish("Mera naam Reyansh hai") is True
    assert looks_like_hinglish("मेरा नाम है") is False
    assert fast_text_language("नमस्ते", "en") == ("hi", "devanagari")
    assert fast_text_language("mera naam kya hai", "en") == ("hi", "hinglish")
    assert fast_text_language("hello there", "en") == ("en", "ascii_target_en")
    assert fast_text_language("hello there", "hi") is None
    assert fast_text_language("café time", "en") is None
    assert fast_text_language("   ", "en") is None


def test_pick_allowed_language_rejects_low_confidence_switch() -> None:
    probs = [("fr", 0.9), ("hi", 0.05), ("en", 0.05)]
    assert pick_allowed_language("fr", ["en", "hi"], "en", probs) == "en"
    strong = [("fr", 0.7), ("hi", 0.25), ("en", 0.05)]
    assert pick_allowed_language("fr", ["en", "hi"], "en", strong) == "hi"


def test_language_identifier_reports_confidence_and_reason(monkeypatch) -> None:
    lid = LanguageIdentifier(fallback_language="en")
    lid._model = SimpleNamespace()
    monkeypatch.setattr(lid, "_detect_with_model", lambda pcm, sr: "es")
    lid._last_probs = [("es", 0.91), ("en", 0.09)]
    result = lid.detect(b"\x00\x10" * 80, 16000)
    assert result.language == "es"
    assert result.reason == "detected"
    assert result.confidence == 0.91

    lid._last_probs = [("it", 0.8), ("es", 0.1), ("en", 0.1)]
    lid.set_allowed_languages(["en", "es"])
    monkeypatch.setattr(lid, "_detect_with_model", lambda pcm, sr: "it")
    constrained = lid.detect(b"\x00\x10" * 80, 16000)
    assert constrained.language == "en"
    assert constrained.reason == "constrained"
    assert constrained.confidence == 0.1


def test_language_identifier_low_confidence_does_not_switch(monkeypatch) -> None:
    lid = LanguageIdentifier(fallback_language="en", allowed_languages=["en", "es"])
    lid._model = SimpleNamespace()
    lid._last_probs = [("fr", 0.9), ("es", 0.05), ("en", 0.05)]
    monkeypatch.setattr(lid, "_detect_with_model", lambda pcm, sr: "fr")
    result = lid.detect(b"\x00\x10" * 80, 16000)
    assert result.language == "en"


def test_language_detection_fallback_has_no_confidence() -> None:
    detection = LanguageDetection(language="en", fallback=True, reason="empty_audio")
    assert detection.confidence is None


def _pipeline(lid=None, translator=None):
    return Pipeline(
        asr=StubASR(),
        lid=lid or FailingLID(),
        translator=translator or RecordingTranslator(),
    )


def test_pipeline_devanagari_fast_path_skips_model_lid() -> None:
    translator = RecordingTranslator()
    pipeline = _pipeline(translator=translator)
    result = pipeline.run(
        pcm=b"\x00\x01",
        sample_rate=16000,
        target_language="en",
        source_text="नमस्ते दुनिया",
    )
    assert result.source_language == "hi"
    assert result.timings["lid"] == 0.0
    assert result.language_reason == "fast_devanagari"
    assert result.language_confidence == 1.0
    assert result.translated_text == "hello"
    assert translator.calls == [("नमस्ते दुनिया", "hi", "en")]


def test_pipeline_hinglish_fast_path_skips_model_lid() -> None:
    pipeline = _pipeline()
    result = pipeline.run(
        pcm=b"\x00\x01",
        sample_rate=16000,
        target_language="en",
        source_text="mera naam kya hai",
    )
    assert result.source_language == "hi"
    assert result.language_reason == "fast_hinglish"
    assert result.timings["lid"] == 0.0


def test_pipeline_ascii_target_english_skips_lid_and_translation() -> None:
    translator = RecordingTranslator()
    pipeline = _pipeline(translator=translator)
    result = pipeline.run(
        pcm=b"\x00\x01",
        sample_rate=16000,
        target_language="en",
        source_text="hello there",
    )
    assert result.source_language == "en"
    assert result.translation_applied is False
    assert result.translated_text == "hello there"
    assert result.language_reason == "fast_ascii_target_en"
    assert result.timings["lid"] == 0.0
    assert translator.calls == []


def test_pipeline_ascii_target_non_english_uses_model_lid(monkeypatch) -> None:
    calls = {"lid": 0}

    class CountingLID:
        def detect(self, pcm, sample_rate):
            calls["lid"] += 1
            return LanguageDetection(
                language="en", fallback=False, reason="detected", confidence=0.97
            )

    pipeline = _pipeline(lid=CountingLID())
    result = pipeline.run(
        pcm=b"\x00\x01",
        sample_rate=16000,
        target_language="hi",
        source_text="hello there",
    )
    assert calls["lid"] == 1
    assert result.source_language == "en"
    assert result.language_confidence == 0.97
    assert result.language_reason == "detected"


def test_pipeline_fast_path_only_applies_to_auto_detect() -> None:
    pipeline = _pipeline()
    overridden = pipeline.run(
        pcm=b"\x00\x01",
        sample_rate=16000,
        target_language="en",
        source_text="नमस्ते",
        source_language_override="es",
    )
    assert overridden.source_language == "es"
    assert overridden.language_reason == "override"
    provided = pipeline.run(
        pcm=b"\x00\x01",
        sample_rate=16000,
        target_language="en",
        source_text="नमस्ते",
        detected_language="hi",
    )
    assert provided.source_language == "hi"
    assert provided.language_reason == "asr"
