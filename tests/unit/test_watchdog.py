import threading

from voicebridge.app import Watchdog
from voicebridge.audio.vad import VoiceActivityDetector
from voicebridge.context.base import Context
from voicebridge.core.orchestrator import Orchestrator
from voicebridge.core.pipeline import PipelineResult
from voicebridge.core.state_machine import State


class DummyCapture:
    sample_rate = 16000
    block_size = 512
    active = False

    def start(self) -> None:
        self.active = True

    def stop(self) -> None:
        self.active = False

    def read_frame(self, timeout: float = 0.5) -> bytes | None:
        return None


class DummyPipeline:
    def run(self, **kwargs):
        return PipelineResult("a", "en", "a", "en", False)


class DummyInjector:
    def inject(self, text, context) -> None:
        return None


class DummyContext:
    def current(self) -> Context:
        return Context()


def test_watchdog_invokes_restart_callback() -> None:
    calls = {"count": 0}
    fired = threading.Event()

    def on_stall() -> None:
        calls["count"] += 1
        fired.set()

    watchdog = Watchdog(on_stall=on_stall, stall_seconds=0.05, check_seconds=0.02)
    watchdog.start()
    try:
        assert fired.wait(timeout=2.0)
        assert calls["count"] >= 1
    finally:
        watchdog.stop()
        assert watchdog._thread is not None
        assert not watchdog._thread.is_alive()


def test_recover_from_stall_resets_orchestrator() -> None:
    orchestrator = Orchestrator(
        capture=DummyCapture(),
        vad=VoiceActivityDetector(),
        pipeline=DummyPipeline(),
        injector=DummyInjector(),
        context=DummyContext(),
    )
    orchestrator.state.transition(State.LISTENING)
    orchestrator._busy = True
    orchestrator.recover_from_stall()
    assert orchestrator.busy is False
    assert orchestrator.state.state is State.IDLE
