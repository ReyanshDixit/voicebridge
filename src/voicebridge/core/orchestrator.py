import asyncio
import contextlib
import threading
from collections.abc import Callable
from dataclasses import dataclass

from voicebridge.audio.capture import AudioCapture
from voicebridge.audio.vad import VoiceActivityDetector
from voicebridge.config import load_settings
from voicebridge.context.base import ContextProvider
from voicebridge.core.events import Event, EventType
from voicebridge.core.pipeline import Pipeline, PipelineResult
from voicebridge.core.state_machine import State, StateMachine
from voicebridge.focus.base import FocusDetector, FocusTarget
from voicebridge.focus.gating import should_inject, should_listen
from voicebridge.injection.base import TextInjector
from voicebridge.logging_setup import get_logger

log = get_logger(__name__)

EVENT_QUEUE_MAXSIZE = 32
STATE_STAGE_LABELS: dict[State, str] = {
    State.LISTENING: "Listening",
    State.TRANSCRIBING: "Transcribing",
    State.TRANSLATING: "Translating",
}


def confirm_preview(result: PipelineResult) -> str | None:
    from voicebridge.ui.preview_window import confirm_preview as preview

    return preview(result)


@dataclass
class OrchestratorConfig:
    max_retries: int = 2
    preview_enabled: bool = True
    auto_inject: bool = False
    live_preview: bool = True
    require_focus: bool = False


class Orchestrator:
    def __init__(
        self,
        capture: AudioCapture,
        vad: VoiceActivityDetector,
        pipeline: Pipeline,
        injector: TextInjector,
        context: ContextProvider,
        config: OrchestratorConfig | None = None,
        focus_detector: FocusDetector | None = None,
        on_partial: Callable[[str], None] | None = None,
        on_state: Callable[[State], None] | None = None,
        on_stage: Callable[[str], None] | None = None,
    ) -> None:
        self.capture = capture
        self.vad = vad
        self.pipeline = pipeline
        self.injector = injector
        self.context = context
        self.config = config or OrchestratorConfig()
        self.focus_detector = focus_detector
        self.on_partial = on_partial
        self.on_state = on_state
        self.on_stage = on_stage
        self._live_preview: object | None = None
        self.state = StateMachine()
        self._running = False
        self._busy = False
        self._queue: asyncio.Queue[Event] = asyncio.Queue(maxsize=EVENT_QUEUE_MAXSIZE)
        self._cancel = threading.Event()
        self._session_task: asyncio.Task[None] | None = None
        self._injected: list[str] = []
        self._session_target: FocusTarget | None = None
        self.state.on_change(self._notify_state)

    @property
    def busy(self) -> bool:
        return self._busy

    def _notify_state(self, previous: State, target: State) -> None:
        if self.on_state is not None:
            try:
                self.on_state(target)
            except Exception as exc:
                log.warning("state_callback_failed", error=str(exc))
        self._notify_stage(STATE_STAGE_LABELS.get(target))

    def _notify_stage(self, label: str | None) -> None:
        if label is None:
            return
        if self.on_stage is not None:
            try:
                self.on_stage(label)
            except Exception as exc:
                log.warning("stage_callback_failed", error=str(exc))
        live = self._live_preview
        setter = getattr(live, "set_stage", None)
        if callable(setter):
            try:
                setter(label)
            except Exception as exc:
                log.warning("live_stage_update_failed", error=str(exc))

    async def start(self) -> None:
        self._running = True
        await self._loop()

    async def stop(self) -> None:
        self._running = False
        self.request_cancel()
        self._enqueue(Event(type=EventType.CANCEL))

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
        if self.on_state is not None:
            self.on_state(State.IDLE)

    async def submit(self, event: Event) -> None:
        if event.type is EventType.CANCEL:
            self.request_cancel()
        if event.type is EventType.TRIGGER and self._busy:
            log.info("trigger_ignored_busy")
            return
        self._enqueue(event)

    def _enqueue(self, event: Event) -> None:
        try:
            self._queue.put_nowait(event)
        except asyncio.QueueFull:
            if event.type is EventType.CANCEL:
                with contextlib.suppress(asyncio.QueueEmpty):
                    self._queue.get_nowait()
                try:
                    self._queue.put_nowait(event)
                    return
                except asyncio.QueueFull:
                    log.warning("orchestrator_queue_full", event_type=event.type.value)
                    return
            log.warning("orchestrator_queue_full", event_type=event.type.value)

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
            if self.on_state is not None:
                self.on_state(State.IDLE)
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
            self._session_target = None
            if self.on_partial is not None:
                self.on_partial("")

    def _current_focus(self) -> FocusTarget | None:
        if self.focus_detector is None:
            return None
        try:
            return self.focus_detector.snapshot()
        except Exception as exc:
            log.warning("focus_snapshot_failed", error=str(exc))
            return FocusTarget()

    def _focus_still_valid(self) -> bool:
        if self.focus_detector is None or not self.config.require_focus:
            return True
        current = self._current_focus()
        if current is None:
            return False
        settings = load_settings()
        if current.secure:
            return False
        if not should_listen(True, current) and settings.enabled:
            return False
        return not (
            self._session_target is not None and not self._session_target.same_target(current)
        )

    async def _handle_trigger(self) -> None:
        settings = load_settings()
        self.vad.silence_seconds = float(getattr(settings, "silence_seconds", 0.65))
        focus = self._current_focus()
        if self.config.require_focus:
            if focus is None or focus.secure or not should_listen(True, focus):
                log.info("trigger_skipped_unfocused")
                self._transition(State.IDLE)
                return
            self._session_target = focus
            arm = getattr(self.injector, "arm", None)
            if callable(arm):
                arm(focus)
        self._transition(State.LISTENING)
        asr = getattr(self.pipeline, "asr", None)
        live = None
        streamed_text = None
        detected_language = settings.source_language_override
        source_languages = list(settings.source_languages)
        apply_languages = getattr(self.pipeline, "apply_source_languages", None)
        if callable(apply_languages):
            apply_languages(source_languages, settings.source_language_override)
        if asr is not None and callable(getattr(asr, "begin_live", None)):
            try:
                live_language = settings.source_language_override
                if live_language is None and len(source_languages) == 1:
                    live_language = source_languages[0]
                asr.begin_live(live_language)
            except Exception as exc:
                log.warning("asr_live_start_failed", error=str(exc))
        live_preview_enabled = getattr(self.config, "live_preview", True)
        preview_enabled = getattr(settings, "preview_enabled", self.config.preview_enabled)
        auto_inject = getattr(settings, "auto_inject", self.config.auto_inject)
        if live_preview_enabled and preview_enabled and not auto_inject:
            from voicebridge.ui.live_preview import LivePreview

            live = LivePreview(language=settings.target_language or "en")
            self._live_preview = live
            live.start()
        try:
            self.capture.start()
            try:
                pcm = await self._record_until_silence(asr=asr, live=live)
            finally:
                self.capture.stop()
            if asr is not None and callable(getattr(asr, "finish_live", None)):
                try:
                    streamed_text = asr.finish_live()
                    detected_language = (
                        settings.source_language_override
                        or getattr(asr, "last_language", None)
                        or detected_language
                    )
                except Exception as exc:
                    log.warning("asr_live_finish_failed", error=str(exc))
                    streamed_text = None
            if self._cancel.is_set() or not self._focus_still_valid():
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
                    source_text=streamed_text or None,
                    detected_language=detected_language,
                    source_languages=source_languages,
                ),
            )
            if self._cancel.is_set() or not self._focus_still_valid():
                self._transition(State.IDLE)
                return
            if result.translation_applied:
                self._transition(State.TRANSLATING)
            if result.language_fallback:
                log.warning(
                    "language_id_fallback",
                    language=result.source_language,
                )
            self._close_live_preview(live)
            live = None
            final_text = await self._resolve_preview(result, settings)
            if final_text is None or self._cancel.is_set() or not self._focus_still_valid():
                self._transition(State.IDLE)
                return
            current = self._current_focus()
            if current is not None and not should_inject(current, self._session_target):
                log.info("injection_skipped_target_changed")
                self._transition(State.IDLE)
                return
            self._transition(State.INJECTING)
            ctx = self.context.current()
            await loop.run_in_executor(None, self.injector.inject, final_text, ctx)
            self._injected.append(final_text)
            self._transition(State.IDLE)
        finally:
            if live is not None:
                self._close_live_preview(live)
            self._live_preview = None

    def _close_live_preview(self, live: object) -> None:
        close = getattr(live, "close", None)
        if callable(close):
            close()

    async def _record_until_silence(self, asr=None, live=None) -> bytes:
        loop = asyncio.get_event_loop()
        chunks: list[bytes] = []
        speech_started = False
        silent_frames = 0
        frames_per_second = self.capture.sample_rate / self.capture.block_size
        max_silent_frames = int(self.vad.silence_seconds * frames_per_second)
        max_duration_frames = int(30 * self.capture.sample_rate / self.capture.block_size)
        frames_seen = 0
        while frames_seen < max_duration_frames:
            if self._cancel.is_set() or not self._focus_still_valid():
                self.request_cancel()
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
            if speech_started and asr is not None and callable(getattr(asr, "push_live", None)):
                partial = await loop.run_in_executor(None, asr.push_live, frame)
                if partial:
                    if live is not None:
                        live.update(partial)
                    if self.on_partial is not None:
                        self.on_partial(partial)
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
        from voicebridge.ui.dispatch import call_on_ui

        decision = await loop.run_in_executor(
            None,
            lambda: call_on_ui(lambda: confirm_preview(result)),
        )
        if decision is None:
            return None
        return decision
