import asyncio

import pytest

from voicebridge.audio.vad import VoiceActivityDetector
from voicebridge.context.base import Context
from voicebridge.core.events import Event, EventType
from voicebridge.core.orchestrator import Orchestrator, OrchestratorConfig
from voicebridge.core.pipeline import PipelineResult
from voicebridge.focus.base import FocusTarget
from voicebridge.focus.static import StaticFocusDetector
from voicebridge.injection.guard import GuardedInjector
from voicebridge.settings.schema import Settings

SPEECH = b"\x00\x40" * 512
SILENCE = b"\x00\x00" * 512


class FakeCapture:
    def __init__(self, frames: list[bytes]) -> None:
        self.sample_rate = 16000
        self.block_size = 512
        self.frames = list(frames)
        self.active = False
        self.started = 0

    def start(self) -> None:
        self.started += 1
        self.active = True

    def stop(self) -> None:
        self.active = False

    def read_frame(self, timeout: float = 0.5) -> bytes | None:
        import time

        time.sleep(0.01)
        if self.frames:
            return self.frames.pop(0)
        return SILENCE if self.active else None


class FakePipeline:
    def run(self, **kwargs):
        return PipelineResult("src", "hi", "My name is reyansh", "en", True)


class FakeContext:
    def current(self) -> Context:
        return Context(window_title="Telegram")


class InnerInjector:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def inject(self, text: str, context: Context) -> None:
        self.calls.append(text)


@pytest.mark.asyncio
async def test_focus_change_during_session_skips_injection(monkeypatch) -> None:
    settings = Settings(preview_enabled=False, auto_inject=True, enabled=True)
    monkeypatch.setattr("voicebridge.core.orchestrator.load_settings", lambda: settings)
    original = FocusTarget(editable=True, app_name="Telegram", element_id="box", pid=3)
    detector = StaticFocusDetector(original)
    inner = InnerInjector()
    injector = GuardedInjector(inner, detector)
    frames = [SPEECH] * 4 + [SILENCE] * 40
    capture = FakeCapture(frames)
    orchestrator = Orchestrator(
        capture=capture,
        vad=VoiceActivityDetector(silence_seconds=0.1),
        pipeline=FakePipeline(),
        injector=injector,
        context=FakeContext(),
        config=OrchestratorConfig(
            preview_enabled=False,
            auto_inject=True,
            require_focus=True,
        ),
        focus_detector=detector,
    )

    async def switch_focus() -> None:
        await asyncio.sleep(0.05)
        detector.set_target(FocusTarget(editable=True, app_name="Notes", element_id="other", pid=8))

    task = asyncio.create_task(orchestrator.start())
    switcher = asyncio.create_task(switch_focus())
    await orchestrator.submit(Event(type=EventType.TRIGGER))
    await orchestrator.wait_until_idle(timeout=5)
    await orchestrator.stop()
    await switcher
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert inner.calls == []


@pytest.mark.asyncio
async def test_unfocused_trigger_does_not_capture(monkeypatch) -> None:
    settings = Settings(preview_enabled=False, auto_inject=True, enabled=True)
    monkeypatch.setattr("voicebridge.core.orchestrator.load_settings", lambda: settings)
    detector = StaticFocusDetector(FocusTarget(editable=False, app_name="Desktop"))
    capture = FakeCapture([SPEECH] * 4)
    orchestrator = Orchestrator(
        capture=capture,
        vad=VoiceActivityDetector(silence_seconds=0.1),
        pipeline=FakePipeline(),
        injector=InnerInjector(),
        context=FakeContext(),
        config=OrchestratorConfig(require_focus=True, preview_enabled=False, auto_inject=True),
        focus_detector=detector,
    )
    task = asyncio.create_task(orchestrator.start())
    await orchestrator.submit(Event(type=EventType.TRIGGER))
    await orchestrator.wait_until_idle(timeout=5)
    await orchestrator.stop()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert capture.started == 0
