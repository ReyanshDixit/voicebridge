import pytest

from voicebridge.core.pipeline import Pipeline


class EchoASR:
    def transcribe(self, pcm, sample_rate):
        return "hello world"


class EnglishLID:
    def detect(self, pcm, sample_rate):
        return "en"


class UppercaseTranslator:
    def translate(self, text, source, target):
        return text.upper()


def test_pipeline_same_language_no_translation():
    pipeline = Pipeline(EchoASR(), EnglishLID(), UppercaseTranslator())
    result = pipeline.run(b"\x00\x01", 16000, "en")
    assert result.translated_text == "hello world"
    assert result.translation_applied is False


def test_pipeline_cross_language_translates():
    pipeline = Pipeline(EchoASR(), EnglishLID(), UppercaseTranslator())
    result = pipeline.run(b"\x00\x01", 16000, "hi")
    assert result.translated_text == "HELLO WORLD"
    assert result.translation_applied is True


@pytest.mark.parametrize("target", ["es", "fr", "de", "ja"])
def test_pipeline_multiple_targets(target):
    pipeline = Pipeline(EchoASR(), EnglishLID(), UppercaseTranslator())
    result = pipeline.run(b"\x00\x01", 16000, target)
    assert result.translation_applied is True
