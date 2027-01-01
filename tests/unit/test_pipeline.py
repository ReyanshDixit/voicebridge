from voicebridge.core.pipeline import Pipeline


class StubASR:
    def __init__(self, text):
        self.text = text

    def transcribe(self, pcm, sample_rate):
        return self.text


class StubLID:
    def __init__(self, lang):
        self.lang = lang

    def detect(self, pcm, sample_rate):
        return self.lang


class StubTranslator:
    def __init__(self, mapping):
        self.mapping = mapping

    def translate(self, text, source, target):
        return self.mapping.get((source, target, text), text)


def test_translate_when_languages_differ():
    pipeline = Pipeline(
        asr=StubASR("namaste"),
        lid=StubLID("hi"),
        translator=StubTranslator({("hi", "en", "namaste"): "hello"}),
    )
    result = pipeline.run(pcm=b"\x00\x01", sample_rate=16000, target_language="en")
    assert result.translation_applied is True
    assert result.translated_text == "hello"


def test_skip_translation_when_same_language():
    pipeline = Pipeline(
        asr=StubASR("hello"),
        lid=StubLID("en"),
        translator=StubTranslator({}),
    )
    result = pipeline.run(pcm=b"\x00\x01", sample_rate=16000, target_language="en")
    assert result.translation_applied is False
    assert result.translated_text == "hello"


def test_override_source_language():
    pipeline = Pipeline(
        asr=StubASR("namaste"),
        lid=StubLID("en"),
        translator=StubTranslator({("hi", "en", "namaste"): "hello"}),
    )
    result = pipeline.run(
        pcm=b"\x00\x01",
        sample_rate=16000,
        target_language="en",
        source_language_override="hi",
    )
    assert result.translation_applied is True
