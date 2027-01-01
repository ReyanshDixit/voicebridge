import time

from voicebridge.core.pipeline import Pipeline


class SlowASR:
    def transcribe(self, pcm, sample_rate):
        time.sleep(0.15)
        return "hello"


class SlowLID:
    def detect(self, pcm, sample_rate):
        time.sleep(0.15)
        return "en"


class SlowTranslator:
    def translate(self, text, source, target):
        time.sleep(0.01)
        return "नमस्ते" if target == "hi" else text


def test_source_override_skips_language_id() -> None:
    pipeline = Pipeline(SlowASR(), SlowLID(), SlowTranslator())
    result = pipeline.run(
        pcm=b"\x00\x01",
        sample_rate=16000,
        target_language="hi",
        source_language_override="en",
    )
    assert result.timings["lid"] == 0.0
    assert result.source_language == "en"
    assert result.translated_text == "नमस्ते"


def test_concurrent_asr_and_lid_faster_than_sequential() -> None:
    pipeline = Pipeline(SlowASR(), SlowLID(), None)
    started = time.perf_counter()
    result = pipeline.run(pcm=b"\x00\x01", sample_rate=16000, target_language="en")
    elapsed = time.perf_counter() - started
    assert result.source_text == "hello"
    sequential = result.timings["asr"] + result.timings["lid"]
    assert result.timings["asr"] >= 0.12
    assert result.timings["lid"] >= 0.12
    assert elapsed < sequential - 0.05


def test_precomputed_source_text_skips_asr() -> None:
    pipeline = Pipeline(SlowASR(), SlowLID(), None)
    result = pipeline.run(
        pcm=b"\x00\x01",
        sample_rate=16000,
        target_language="en",
        source_text="already transcribed",
        detected_language="en",
    )
    assert result.source_text == "already transcribed"
    assert result.timings["asr"] == 0.0
    assert result.timings["lid"] == 0.0
