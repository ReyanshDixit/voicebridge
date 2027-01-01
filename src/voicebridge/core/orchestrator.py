import asyncio
import threading
from dataclasses import dataclass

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
        self._busy = False
        self._queue: asyncio.Queue[Event] = asyncio.Queue()
        self._cancel = threading.Event()
        self._session_task: asyncio.Task[None] | None = None
        self._injected: list[str] = []

    @property
    def busy(self) -> bool:
        return self._busy

    async def start(self) -> None:
        self._running = True
        await self._loop()

    async def stop(self) -> None:
        self._running = False
        self.request_cancel()
        await self._queue.put(Event(type=EventType.CANCEL))

    def request_cancel(self) -> None:
        self._cancel.set()
        try:
            self.capture.stop()
        except Exception as exc:
            log.warning("capture_stop_failed", error=str(exc))

    def recover_from_stall(self) -> None:
        self.request_cancel()
        task = self._session_task
        if task is not None and not task.done():
            task.cancel()
        self._busy = False
        self.state.reset()
        self._running = True

    async def submit(self, event: Event) -> None:
        if event.type is EventType.CANCEL:
            self.request_cancel()
        if event.type is EventType.TRIGGER and self._busy:
            log.info("trigger_ignored_busy")
            return
        await self._queue.put(event)

    async def _loop(self) -> None:
        while self._running:
            event = await self._queue.get()
            try:
                await self._handle(event)
            except Exception as exc:
                log.error("orchestrator_error", error=str(exc))
                self._transition(State.ERROR)
                self._transition(State.IDLE)
                self._busy = False

    def _transition(self, target: State) -> None:
        if self.state.state is target:
            return
        if self.state.can_transition(target):
            self.state.transition(target)
            return
        if target is State.IDLE:
            self.state.reset()
            return
        if self.state.can_transition(State.ERROR):
            self.state.transition(State.ERROR)
        if target is State.ERROR:
            return
        if self.state.state is State.ERROR and self.state.can_transition(State.IDLE):
            self.state.transition(State.IDLE)
        if self.state.can_transition(target):
            self.state.transition(target)

    async def _handle(self, event: Event) -> None:
        if event.type is EventType.TRIGGER:
            if self._busy:
                log.info("trigger_ignored_busy")
                return
            self._busy = True
            self._cancel.clear()
            self._session_task = asyncio.create_task(self._run_session())
        elif event.type is EventType.CANCEL:
            self.request_cancel()

    async def wait_until_idle(self, timeout: float = 5.0) -> None:
        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout
        await asyncio.sleep(0)
        while (
            self._busy
            or (self._session_task is not None and not self._session_task.done())
            or not self._queue.empty()
        ):
            if loop.time() >= deadline:
                raise TimeoutError("orchestrator session did not finish")
            await asyncio.sleep(0.01)

    async def _run_session(self) -> None:
        try:
            await self._handle_trigger()
        except asyncio.CancelledError:
            self.request_cancel()
            self._transition(State.IDLE)
            raise
        except Exception as exc:
            log.error("orchestrator_error", error=str(exc))
            self._transition(State.ERROR)
            self._transition(State.IDLE)
        finally:
            try:
                self.capture.stop()
            except Exception as exc:
                log.warning("capture_stop_failed", error=str(exc))
            self._busy = False
            self._session_task = None

    async def _handle_trigger(self) -> None:
        settings = load_settings()
        self._transition(State.LISTENING)
        self.capture.start()
        try:
            pcm = await self._record_until_silence()
        finally:
            self.capture.stop()
        if self._cancel.is_set():
            self._transition(State.IDLE)
            return
        if not pcm:
            log.info("empty_recording_skipped")
            self._transition(State.IDLE)
            return
        self._transition(State.TRANSCRIBING)
        loop = asyncio.get_running_loop()
        result = await loop.run_in_executor(
            None,
            lambda: self.pipeline.run(
                pcm=pcm,
                sample_rate=self.capture.sample_rate,
                target_language=settings.target_language,
                source_language_override=settings.source_language_override,
            ),
        )
        if self._cancel.is_set():
            self._transition(State.IDLE)
            return
        if result.translation_applied:
            self._transition(State.TRANSLATING)
        if result.language_fallback:
            log.warning(
                "language_id_fallback",
                language=result.source_language,
            )
        final_text = await self._resolve_preview(result, settings)
        if final_text is None or self._cancel.is_set():
            self._transition(State.IDLE)
            return
        self._transition(State.INJECTING)
        ctx = self.context.current()
        await loop.run_in_executor(None, self.injector.inject, final_text, ctx)
        self._injected.append(final_text)
        self._transition(State.IDLE)

    async def _record_until_silence(self) -> bytes:
        loop = asyncio.get_event_loop()
        chunks: list[bytes] = []
        speech_started = False
        silent_frames = 0
        frames_per_second = self.capture.sample_rate / self.capture.block_size
        max_silent_frames = int(self.vad.silence_seconds * frames_per_second)
        max_duration_frames = int(30 * self.capture.sample_rate / self.capture.block_size)
        frames_seen = 0
        while frames_seen < max_duration_frames:
            if self._cancel.is_set():
                break
            frame = await loop.run_in_executor(None, self.capture.read_frame)
            if self._cancel.is_set():
                break
            if frame is None:
                if getattr(self.capture, "active", False):
                    continue
                break
            if not frame:
                continue
            frames_seen += 1
            if self.vad.is_speech(frame):
                speech_started = True
                silent_frames = 0
                chunks.append(frame)
            elif speech_started:
                silent_frames += 1
                chunks.append(frame)
                if silent_frames >= max_silent_frames:
                    break
        if not speech_started:
            return b""
        return b"".join(chunks)

    async def _resolve_preview(self, result: PipelineResult, settings) -> str | None:
        preview_enabled = getattr(settings, "preview_enabled", self.config.preview_enabled)
        auto_inject = getattr(settings, "auto_inject", self.config.auto_inject)
        if auto_inject or not preview_enabled:
            return result.translated_text
        self._transition(State.PREVIEW)
        loop = asyncio.get_event_loop()
        decision = await loop.run_in_executor(None, confirm_preview, result)
        if decision is None:
            return None
        return decision
