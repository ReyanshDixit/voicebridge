import asyncio
import uuid
from dataclasses import dataclass
from typing import Awaitable, Callable

from voicebridge.audio.capture import AudioCapture
from voicebridge.audio.vad import VoiceActivityDetector
from voicebridge.config import load_settings
from voicebridge.context.base import ContextProvider
from voicebridge.core.events import Event, EventType
from voicebridge.core.pipeline import Pipeline, PipelineResult
from voicebridge.core.state_machine import State, StateMachine
from voicebridge.injection.base import TextInjector
from voicebridge.logging_setup import get_logger
from voicebridge.ui.preview_window import confirm_preview


log = get_logger(__name__)


@dataclass
class OrchestratorConfig:
    max_retries: int = 2
    preview_enabled: bool = True
    auto_inject: bool = False


class Orchestrator:
    def __init__(
        self,
        capture: AudioCapture,
        vad: VoiceActivityDetector,
        pipeline: Pipeline,
        injector: TextInjector,
        context: ContextProvider,
        config: OrchestratorConfig | None = None,
    ) -> None:
        self.capture = capture
        self.vad = vad
        self.pipeline = pipeline
        self.injector = injector
        self.context = context
        self.config = config or OrchestratorConfig()
        self.state = StateMachine()
        self._running = False
        self._queue: asyncio.Queue[Event] = asyncio.Queue()

    async def start(self) -> None:
        self._running = True
        await self._loop()

    async def stop(self) -> None:
        self._running = False
        await self._queue.put(Event(type=EventType.CANCEL))

    async def submit(self, event: Event) -> None:
        await self._queue.put(event)

    async def _loop(self) -> None:
        while self._running:
            event = await self._queue.get()
            try:
                await self._handle(event)
            except Exception as exc:
                log.error("orchestrator_error", error=str(exc))
                self._safe_transition(State.ERROR)
                self._safe_transition(State.IDLE)

    def _safe_transition(self, target: State) -> None:
        try:
            if self.state.can_transition(target):
                self.state.transition(target)
        except ValueError:
            self.state._state = target

    async def _handle(self, event: Event) -> None:
        if event.type is EventType.TRIGGER:
            await self._handle_trigger(event)
        elif event.type is EventType.CANCEL:
            self._safe_transition(State.IDLE)

    async def _handle_trigger(self, event: Event) -> None:
        correlation_id = event.correlation_id or uuid.uuid4().hex
        settings = load_settings()
        self._safe_transition(State.LISTENING)
        self.capture.start()
        try:
            pcm = await self._record_until_silence()
        finally:
            self.capture.stop()
        self._safe_transition(State.TRANSCRIBING)
        result = self.pipeline.run(
            pcm=pcm,
            sample_rate=self.capture.sample_rate,
            target_language=settings.target_language,
            source_language_override=settings.source_language_override,
        )
        if result.translation_applied:
            self._safe_transition(State.TRANSLATING)
        final_text = await self._resolve_preview(result, settings)
        self._safe_transition(State.INJECTING)
        ctx = self.context.current()
        self.injector.inject(final_text, ctx)
        self._safe_transition(State.IDLE)

    async def _record_until_silence(self) -> bytes:
        loop = asyncio.get_event_loop()
        chunks: list[bytes] = []
        speech_started = False
        silent_frames = 0
        max_silent_frames = int(self.vad.silence_seconds * self.capture.sample_rate / self.capture.block_size)
        max_duration_frames = int(30 * self.capture.sample_rate / self.capture.block_size)
        for _ in range(max_duration_frames):
            frame = await loop.run_in_executor(None, self.capture.read_frame)
            if frame is None:
                break
            if self.vad.is_speech(frame):
                speech_started = True
                silent_frames = 0
                chunks.append(frame)
            elif speech_started:
                silent_frames += 1
                chunks.append(frame)
                if silent_frames >= max_silent_frames:
                    break
        return b"".join(chunks)

    async def _resolve_preview(self, result: PipelineResult, settings) -> str:
        if self.config.auto_inject or not self.config.preview_enabled:
            return result.translated_text
        self._safe_transition(State.PREVIEW)
        loop = asyncio.get_event_loop()
        decision = await loop.run_in_executor(None, confirm_preview, result)
        if decision is None:
            self._safe_transition(State.IDLE)
            raise RuntimeError("preview cancelled")
        return decision
