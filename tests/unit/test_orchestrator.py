import asyncio
import time

import pytest

from voicebridge.audio.vad import VoiceActivityDetector
from voicebridge.context.base import Context
from voicebridge.core.events import Event, EventType
from voicebridge.core.orchestrator import Orchestrator, OrchestratorConfig
from voicebridge.core.pipeline import PipelineResult
from voicebridge.core.state_machine import State
from voicebridge.settings.schema import Settings

SPEECH = b"\x00\x40" * 512
SILENCE = b"\x00\x00" * 512


class FakeCapture:
    def __init__(self, frames: list[bytes] | None = None, block: bool = False) -> None:
        self.sample_rate = 16000
        self.block_size = 512
        self.frames = list(frames or [])
        self.started = 0
        self.stopped = 0
        self.active = False
        self.block = block
        self._released = asyncio.Event()

    def start(self) -> None:
        self.started += 1
        self.active = True

    def stop(self) -> None:
        self.stopped += 1
        self.active = False
        self._released.set()

    def read_frame(self, timeout: float = 0.5) -> bytes | None:
        if self.block and self.active:
            time.sleep(min(timeout, 0.05))
            if self.active:
                return SPEECH
            return None
        if not self.active and not self.frames:
            return None
        if self.frames:
            return self.frames.pop(0)
        return SILENCE


class FakePipeline:
    def __init__(self, translated: str = "hello", translation_applied: bool = False) -> None:
        self.translated = translated
        self.translation_applied = translation_applied
        self.calls = 0
        self.last_pcm = b""

    def run(
        self,
        pcm,
        sample_rate,
        target_language,
        source_language_override=None,
        source_text=None,
        detected_language=None,
        source_languages=None,
    ):
        self.calls += 1
        self.last_pcm = pcm
        time.sleep(0.05)
        return PipelineResult(
            source_text=self.translated,
            source_language="en",
            translated_text=self.translated,
            target_language=target_language,
            translation_applied=self.translation_applied,
        )


class FakeInjector:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def inject(self, text: str, context: Context) -> None:
        self.calls.append(text)


class FakeContext:
    def current(self) -> Context:
        return Context(window_title="Test")


def _speech_frames(count: int = 4) -> list[bytes]:
    return [SPEECH] * count + [SILENCE] * 50


async def _run_session(orchestrator: Orchestrator) -> list[tuple[State, State]]:
    history: list[tuple[State, State]] = []
    orchestrator.state.on_change(lambda prev, nxt: history.append((prev, nxt)))
    task = asyncio.create_task(orchestrator.start())
    await orchestrator.submit(Event(type=EventType.TRIGGER))
    await orchestrator.wait_until_idle(timeout=5)
    await orchestrator.stop()
    try:
        await asyncio.wait_for(task, timeout=1)
    except (TimeoutError, asyncio.CancelledError):
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    return history


@pytest.fixture
def settings(monkeypatch):
    current = Settings(preview_enabled=True, auto_inject=False, target_language="en")
    monkeypatch.setattr("voicebridge.core.orchestrator.load_settings", lambda: current)
    return current


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("preview_enabled", "auto_inject", "expect_preview"),
    [
        (True, False, True),
        (True, True, False),
        (False, False, False),
        (False, True, False),
    ],
)
async def test_preview_auto_inject_combinations(
    monkeypatch, settings, preview_enabled, auto_inject, expect_preview
):
    settings.preview_enabled = preview_enabled
    settings.auto_inject = auto_inject
    preview_calls = {"count": 0}

    def fake_preview(result):
        preview_calls["count"] += 1
        return result.translated_text

    monkeypatch.setattr("voicebridge.core.orchestrator.confirm_preview", fake_preview)
    injector = FakeInjector()
    pipeline = FakePipeline(translation_applied=True)
    orchestrator = Orchestrator(
        capture=FakeCapture(_speech_frames()),
        vad=VoiceActivityDetector(silence_seconds=0.1),
        pipeline=pipeline,
        injector=injector,
        context=FakeContext(),
        config=OrchestratorConfig(preview_enabled=preview_enabled, auto_inject=auto_inject),
    )
    history = await _run_session(orchestrator)
    states = [nxt for _, nxt in history]
    assert State.LISTENING in states
    assert State.TRANSCRIBING in states
    assert State.TRANSLATING in states
    if expect_preview:
        assert State.PREVIEW in states
        assert preview_calls["count"] == 1
    else:
        assert State.PREVIEW not in states
        assert preview_calls["count"] == 0
    assert State.INJECTING in states
    assert states[-1] is State.IDLE
    assert injector.calls == ["hello"]
    injecting_at = states.index(State.INJECTING)
    assert states[injecting_at - 1] in {State.PREVIEW, State.TRANSLATING, State.TRANSCRIBING}


@pytest.mark.asyncio
async def test_cancel_during_recording_prevents_injection(monkeypatch, settings):
    monkeypatch.setattr(
        "voicebridge.core.orchestrator.confirm_preview",
        lambda result: result.translated_text,
    )
    injector = FakeInjector()
    pipeline = FakePipeline()
    capture = FakeCapture(block=True)
    orchestrator = Orchestrator(
        capture=capture,
        vad=VoiceActivityDetector(silence_seconds=5.0),
        pipeline=pipeline,
        injector=injector,
        context=FakeContext(),
        config=OrchestratorConfig(preview_enabled=False, auto_inject=True),
    )
    task = asyncio.create_task(orchestrator.start())
    await orchestrator.submit(Event(type=EventType.TRIGGER))
    await asyncio.sleep(0.1)
    await orchestrator.submit(Event(type=EventType.CANCEL))
    await orchestrator.wait_until_idle(timeout=5)
    await orchestrator.stop()
    try:
        await asyncio.wait_for(task, timeout=1)
    except (TimeoutError, asyncio.CancelledError):
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    assert injector.calls == []
    assert pipeline.calls == 0
    assert capture.stopped >= 1
    assert orchestrator.state.state is State.IDLE


@pytest.mark.asyncio
async def test_double_trigger_does_not_queue_second_recording(monkeypatch, settings):
    monkeypatch.setattr(
        "voicebridge.core.orchestrator.confirm_preview",
        lambda result: result.translated_text,
    )
    capture = FakeCapture(block=True)
    orchestrator = Orchestrator(
        capture=capture,
        vad=VoiceActivityDetector(silence_seconds=5.0),
        pipeline=FakePipeline(),
        injector=FakeInjector(),
        context=FakeContext(),
        config=OrchestratorConfig(preview_enabled=False, auto_inject=True),
    )
    task = asyncio.create_task(orchestrator.start())
    await orchestrator.submit(Event(type=EventType.TRIGGER))
    await asyncio.sleep(0.05)
    await orchestrator.submit(Event(type=EventType.TRIGGER))
    await asyncio.sleep(0.05)
    assert capture.started == 1
    await orchestrator.submit(Event(type=EventType.CANCEL))
    await orchestrator.wait_until_idle(timeout=5)
    await orchestrator.stop()
    try:
        await asyncio.wait_for(task, timeout=1)
    except (TimeoutError, asyncio.CancelledError):
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    assert capture.started == 1


@pytest.mark.asyncio
async def test_pipeline_runs_off_event_loop(monkeypatch, settings):
    monkeypatch.setattr(
        "voicebridge.core.orchestrator.confirm_preview",
        lambda result: result.translated_text,
    )
    pipeline = FakePipeline()
    orchestrator = Orchestrator(
        capture=FakeCapture(_speech_frames()),
        vad=VoiceActivityDetector(silence_seconds=0.1),
        pipeline=pipeline,
        injector=FakeInjector(),
        context=FakeContext(),
        config=OrchestratorConfig(preview_enabled=False, auto_inject=True),
    )
    beat = {"count": 0}

    async def ticker():
        while True:
            beat["count"] += 1
            await asyncio.sleep(0.01)

    tick = asyncio.create_task(ticker())
    await _run_session(orchestrator)
    tick.cancel()
    with pytest.raises(asyncio.CancelledError):
        await tick
    assert pipeline.calls == 1
    assert beat["count"] > 1
