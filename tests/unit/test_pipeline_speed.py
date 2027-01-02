import time

from voicebridge.core.pipeline import Pipeline


class StubASR:
    def transcribe(self, pcm, sample_rate):
        return "hello"


class StubLID:
    def detect(self, pcm, sample_rate):
        return "en"


class CountingTranslator:
    def __init__(self, result="hello", delay=0.0):
        self.result = result
        self.delay = delay
        self.calls = []

    def translate(self, text, source, target):
        self.calls.append((text, source, target))
        if self.delay:
            time.sleep(self.delay)
        if callable(self.result):
            return self.result(text, source, target)
        return self.result


def _boom(text, source, target):
    raise RuntimeError("translate down")


def _run(pipeline, text="namaste", source="hi", target="en"):
    return pipeline.run(
        pcm=b"\x00\x01",
        sample_rate=16000,
        target_language=target,
        source_text=text,
        detected_language=source,
    )


def test_translation_cache_hit_and_miss() -> None:
    translator = CountingTranslator("hello")
    pipeline = Pipeline(StubASR(), StubLID(), translator)
    first = _run(pipeline)
    second = _run(pipeline)
    assert first.translated_text == "hello"
    assert second.translated_text == "hello"
    assert len(translator.calls) == 1
    _run(pipeline, text="namaste", source="hi", target="es")
    assert len(translator.calls) == 2


def test_translation_cache_evicts_least_recently_used() -> None:
    translator = CountingTranslator(lambda text, source, target: f"{text}-{target}")
    pipeline = Pipeline(StubASR(), StubLID(), translator, cache_max_size=2)
    _run(pipeline, text="one", target="en")
    _run(pipeline, text="two", target="en")
    _run(pipeline, text="one", target="en")
    assert len(translator.calls) == 2
    _run(pipeline, text="three", target="en")
    _run(pipeline, text="one", target="en")
    assert len(translator.calls) == 3
    _run(pipeline, text="two", target="en")
    assert len(translator.calls) == 4


def test_cache_key_includes_provider() -> None:
    class TranslatorA:
        def translate(self, text, source, target):
            return "from-a"

    class TranslatorB:
        def translate(self, text, source, target):
            return "from-b"

    pipeline = Pipeline(StubASR(), StubLID(), TranslatorA())
    assert _run(pipeline).translated_text == "from-a"
    pipeline.translator = TranslatorB()
    assert _run(pipeline).translated_text == "from-b"


def test_cache_skips_empty_and_fallback_results() -> None:
    unchanged = CountingTranslator(lambda text, source, target: text)
    pipeline = Pipeline(StubASR(), StubLID(), unchanged)
    _run(pipeline)
    _run(pipeline)
    assert len(unchanged.calls) == 2
    broken = CountingTranslator(lambda text, source, target: "")
    pipeline = Pipeline(StubASR(), StubLID(), broken)
    _run(pipeline)
    _run(pipeline)
    assert len(broken.calls) == 2
    failing = CountingTranslator(_boom)
    pipeline = Pipeline(StubASR(), StubLID(), failing)
    assert _run(pipeline).translation_applied is False
    assert _run(pipeline).translation_applied is False
    assert len(failing.calls) == 2


def test_speculative_translation_reused_by_final_run() -> None:
    translator = CountingTranslator("hello")
    pipeline = Pipeline(StubASR(), StubLID(), translator)
    assert pipeline.speculate("namaste", "hi", "en") == "hello"
    assert pipeline.speculate("namaste", "hi", "en") == "hello"
    result = _run(pipeline)
    assert result.translated_text == "hello"
    assert result.translation_applied is True
    assert len(translator.calls) == 1


def test_speculative_translation_skips_missing_language_or_failure() -> None:
    translator = CountingTranslator(_boom)
    pipeline = Pipeline(StubASR(), StubLID(), translator)
    assert pipeline.speculate("", "hi", "en") is None
    assert pipeline.speculate("namaste", "", "en") is None
    assert pipeline.speculate("namaste", "hi", "en") is None
    assert pipeline.speculate("namaste", "hi", "hi") == "namaste"


def test_warmup_uses_recent_target_language_when_supported() -> None:
    seen = []

    class WarmTranslator:
        def translate(self, text, source, target):
            return text

        def warmup(self, source_language="en", target_language="hi"):
            seen.append((source_language, target_language))

    class WarmASR:
        def warmup(self):
            seen.append("asr")

        def transcribe(self, pcm, sample_rate):
            return "hello"

    pipeline = Pipeline(WarmASR(), StubLID(), WarmTranslator(), target_language="en")
    pipeline.warmup()
    assert seen == ["asr", ("en", "en")]
    seen.clear()
    _run(pipeline, text="hello", source="hi", target="fr")
    pipeline.warmup()
    assert seen[-1] == ("en", "fr")
    seen.clear()
    pipeline.warmup(target_language="de")
    assert seen[-1] == ("en", "de")


def test_warmup_ignores_unsupported_kwarg_and_errors() -> None:
    seen = []

    class PlainWarmup:
        def warmup(self):
            seen.append("plain")

        def translate(self, text, source, target):
            return text

    class BrokenWarmup:
        def warmup(self, **kwargs):
            raise RuntimeError("warmup down")

        def translate(self, text, source, target):
            return text

    pipeline = Pipeline(StubASR(), StubLID(), PlainWarmup())
    pipeline.warmup(target_language="es")
    assert seen == ["plain"]
    pipeline.translator = BrokenWarmup()
    pipeline.warmup(target_language="es")
