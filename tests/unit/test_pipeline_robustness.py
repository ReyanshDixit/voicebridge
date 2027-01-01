import asyncio
import sys
import threading
import time

import pytest

from voicebridge.audio.capture import AudioCapture
from voicebridge.audio.vad import VoiceActivityDetector
from voicebridge.core.events import Event, EventType
from voicebridge.core.orchestrator import EVENT_QUEUE_MAXSIZE, Orchestrator, OrchestratorConfig
from voicebridge.core.pipeline import Pipeline
from voicebridge.settings.schema import Settings
from voicebridge.translation.argos_runtime import ArgosCTranslateEngine, split_sentences
from voicebridge.translation.nllb_provider import NLLBProvider


class SlowTranslator:
    def translate(self, text, source, target):
        time.sleep(0.4)
        return "late"


class BoomTranslator:
    def translate(self, text, source, target):
        raise RuntimeError("translate down")


class StubASR:
    def transcribe(self, pcm, sample_rate):
        return "namaste"


class StubLID:
    def detect(self, pcm, sample_rate):
        return "hi"


def test_translation_timeout_returns_source() -> None:
    pipeline = Pipeline(StubASR(), StubLID(), SlowTranslator(), translate_timeout_s=0.05)
    result = pipeline.run(pcm=b"\x00\x01", sample_rate=16000, target_language="en")
    assert result.translated_text == "namaste"
    assert result.translation_applied is False


def test_translation_failure_does_not_crash() -> None:
    pipeline = Pipeline(StubASR(), StubLID(), BoomTranslator())
    result = pipeline.run(pcm=b"\x00\x01", sample_rate=16000, target_language="en")
    assert result.translated_text == "namaste"
    assert result.translation_applied is False


def test_speech_translate_preferred_for_english() -> None:
    class SpeechASR:
        def transcribe(self, pcm, sample_rate):
            return "मेरा नाम है"

        def translate_to_english(self, pcm, sample_rate, language=None):
            return "My name is reyansh"

    pipeline = Pipeline(SpeechASR(), StubLID(), BoomTranslator())
    result = pipeline.run(pcm=b"\x00\x01", sample_rate=16000, target_language="en")
    assert result.translated_text == "My name is reyansh"
    assert result.translation_applied is True


def test_argos_engine_cache_is_thread_safe(monkeypatch) -> None:
    engine = ArgosCTranslateEngine()
    created = {"count": 0}

    class FakeTranslator:
        def translate_batch(self, batch, **kwargs):
            hyp = type("H", (), {"hypotheses": [["ok"]]})()
            return [hyp]

    class FakeTok:
        def encode(self, sentence):
            return ["x"]

        def decode(self, tokens):
            return "Hello"

    class FakePkg:
        from_code = "en"
        to_code = "hi"
        package_path = "/tmp"
        target_prefix = ""
        tokenizer = FakeTok()

    stub = type(sys)("ctranslate2")

    def make_translator(path, device="cpu"):
        created["count"] += 1
        time.sleep(0.02)
        return FakeTranslator()

    stub.Translator = make_translator
    monkeypatch.setattr(engine, "_package", lambda source, target: FakePkg())
    monkeypatch.setitem(sys.modules, "ctranslate2", stub)
    results: list[str] = []

    def worker() -> None:
        results.append(engine.translate("hello", "en", "hi"))

    threads = [threading.Thread(target=worker) for _ in range(6)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert results == ["Hello"] * 6
    assert created["count"] >= 1
    assert len(engine._translators) == 1
    engine.clear()
    assert engine._translators == {}


def test_nllb_translate_is_serialized() -> None:
    provider = NLLBProvider()
    active = {"count": 0, "max": 0}
    lock = threading.Lock()

    class Tok:
        src_lang = "eng_Latn"

        def __call__(self, text, return_tensors="pt"):
            return {"input_ids": [1]}

        def convert_tokens_to_ids(self, token):
            return 1

        def batch_decode(self, generated, skip_special_tokens=True):
            return ["नमस्ते"]

    class Model:
        def generate(self, **kwargs):
            with lock:
                active["count"] += 1
                active["max"] = max(active["max"], active["count"])
            time.sleep(0.02)
            with lock:
                active["count"] -= 1
            return [[1]]

    provider._tokenizer = Tok()
    provider._model = Model()
    threads = [
        threading.Thread(target=lambda: provider.translate("hello", "en", "hi")) for _ in range(4)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert active["max"] == 1


def test_split_sentences_handles_hindi_danda() -> None:
    assert split_sentences("नमस्ते। आप कैसे हैं?") == ["नमस्ते।", "आप कैसे हैं?"]


def test_audio_queue_is_bounded(monkeypatch) -> None:
    class DummyStream:
        def __init__(self, **kwargs) -> None:
            self.kwargs = kwargs

        def start(self) -> None:
            return None

        def stop(self) -> None:
            return None

        def close(self) -> None:
            return None

    monkeypatch.setattr(
        "voicebridge.audio.capture.sounddevice_backend",
        lambda: type("SD", (), {"InputStream": DummyStream})(),
    )
    capture = AudioCapture()
    assert capture._queue.maxsize == 64
    capture.start()
    for _ in range(80):
        capture._callback(b"\x01\x00" * 4, 4, None, None)
    assert capture._queue.qsize() == 64
    capture.stop()


def test_vad_rejects_odd_and_empty_frames() -> None:
    vad = VoiceActivityDetector()
    assert vad.is_speech(b"") is False
    assert vad.is_speech(b"\x00") is False


@pytest.mark.asyncio
async def test_orchestrator_queue_is_bounded(monkeypatch) -> None:
    settings = Settings(preview_enabled=False, auto_inject=True)
    monkeypatch.setattr("voicebridge.core.orchestrator.load_settings", lambda: settings)

    class Capture:
        sample_rate = 16000
        block_size = 512
        active = False

        def start(self) -> None:
            self.active = True

        def stop(self) -> None:
            self.active = False

        def read_frame(self, timeout: float = 0.5):
            return None

    class Pipe:
        def run(self, **kwargs):
            raise AssertionError("should stay idle")

    orchestrator = Orchestrator(
        capture=Capture(),
        vad=VoiceActivityDetector(),
        pipeline=Pipe(),
        injector=type("I", (), {"inject": lambda self, text, ctx: None})(),
        context=type("C", (), {"current": lambda self: None})(),
        config=OrchestratorConfig(require_focus=False),
    )
    assert orchestrator._queue.maxsize == EVENT_QUEUE_MAXSIZE
    for _ in range(EVENT_QUEUE_MAXSIZE + 5):
        await orchestrator.submit(Event(type=EventType.TRIGGER))
    assert orchestrator._queue.qsize() == EVENT_QUEUE_MAXSIZE
    await orchestrator.submit(Event(type=EventType.CANCEL))
    assert orchestrator._queue.qsize() <= EVENT_QUEUE_MAXSIZE


@pytest.mark.asyncio
async def test_focus_loss_cancels_recording(monkeypatch) -> None:
    from voicebridge.core.pipeline import PipelineResult
    from voicebridge.focus.base import FocusTarget
    from voicebridge.focus.static import StaticFocusDetector

    settings = Settings(preview_enabled=False, auto_inject=True, enabled=True)
    monkeypatch.setattr("voicebridge.core.orchestrator.load_settings", lambda: settings)
    detector = StaticFocusDetector(
        FocusTarget(editable=True, app_name="Telegram", element_id="box", pid=3)
    )
    speech = b"\x00\x40" * 512

    class Capture:
        sample_rate = 16000
        block_size = 512
        active = False
        started = 0

        def start(self) -> None:
            self.started += 1
            self.active = True

        def stop(self) -> None:
            self.active = False

        def read_frame(self, timeout: float = 0.5):
            time.sleep(0.01)
            return speech if self.active else None

    class Pipe:
        calls = 0

        def run(self, **kwargs):
            self.calls += 1
            return PipelineResult("src", "en", "src", "en", False)

    capture = Capture()
    pipeline = Pipe()
    injector_calls: list[str] = []
    orchestrator = Orchestrator(
        capture=capture,
        vad=VoiceActivityDetector(silence_seconds=2.0),
        pipeline=pipeline,
        injector=type("I", (), {"inject": lambda self, text, ctx: injector_calls.append(text)})(),
        context=type("C", (), {"current": lambda self: None})(),
        config=OrchestratorConfig(require_focus=True, preview_enabled=False, auto_inject=True),
        focus_detector=detector,
    )

    async def drop_focus() -> None:
        await asyncio.sleep(0.05)
        detector.set_target(FocusTarget(editable=False, app_name="Desktop"))

    task = asyncio.create_task(orchestrator.start())
    switcher = asyncio.create_task(drop_focus())
    await orchestrator.submit(Event(type=EventType.TRIGGER))
    await orchestrator.wait_until_idle(timeout=5)
    await orchestrator.stop()
    await switcher
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert pipeline.calls == 0
    assert injector_calls == []
    assert capture.started == 1


@pytest.mark.asyncio
async def test_orchestrator_applies_source_languages_at_session_start(monkeypatch) -> None:
    from voicebridge.core.pipeline import PipelineResult
    from voicebridge.focus.base import FocusTarget
    from voicebridge.focus.static import StaticFocusDetector

    settings = Settings(
        preview_enabled=False,
        auto_inject=True,
        enabled=True,
        source_languages=["en", "hi"],
        source_language_override=None,
    )
    monkeypatch.setattr("voicebridge.core.orchestrator.load_settings", lambda: settings)
    applied: dict[str, object] = {}

    class Capture:
        sample_rate = 16000
        block_size = 512
        active = False
        frames = 0

        def start(self) -> None:
            self.active = True
            self.frames = 0

        def stop(self) -> None:
            self.active = False

        def read_frame(self, timeout: float = 0.5):
            if not self.active:
                return None
            self.frames += 1
            if self.frames <= 2:
                return b"\x00\x40" * 512
            return b"\x00\x00" * 512

    class Pipe:
        def apply_source_languages(self, source_languages, source_language_override=None):
            applied["languages"] = tuple(source_languages or ())
            applied["override"] = source_language_override

        def run(self, **kwargs):
            applied["run"] = tuple(kwargs.get("source_languages") or ())
            return PipelineResult("src", "hi", "src", "en", False)

    orchestrator = Orchestrator(
        capture=Capture(),
        vad=VoiceActivityDetector(silence_seconds=0.3),
        pipeline=Pipe(),
        injector=type(
            "I", (), {"inject": lambda self, text, ctx: None, "arm": lambda self, t: None}
        )(),
        context=type("C", (), {"current": lambda self: None})(),
        config=OrchestratorConfig(require_focus=True, preview_enabled=False, auto_inject=True),
        focus_detector=StaticFocusDetector(
            FocusTarget(editable=True, app_name="Telegram", element_id="box", pid=3)
        ),
    )
    task = asyncio.create_task(orchestrator.start())
    await orchestrator.submit(Event(type=EventType.TRIGGER))
    await orchestrator.wait_until_idle(timeout=5)
    await orchestrator.stop()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert applied["languages"] == ("en", "hi")
    assert applied["override"] is None
    assert applied["run"] == ("en", "hi")
