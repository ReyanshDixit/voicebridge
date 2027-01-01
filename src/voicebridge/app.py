import asyncio
import concurrent.futures
import contextlib
import threading
import time
from collections.abc import Callable
from pathlib import Path

from voicebridge.asr.language_id import LanguageIdentifier
from voicebridge.asr.tinyasr_engine import ASREngine
from voicebridge.audio.capture import AudioCapture
from voicebridge.audio.vad import VoiceActivityDetector
from voicebridge.config import load_settings
from voicebridge.context.macos_context import MacOSContextProvider
from voicebridge.context.windows_context import WindowsContextProvider
from voicebridge.core.events import Event, EventType
from voicebridge.core.orchestrator import Orchestrator, OrchestratorConfig
from voicebridge.core.pipeline import Pipeline
from voicebridge.hotkeys.manager import HotkeyManager
from voicebridge.injection.macos_injector import MacOSInjector
from voicebridge.injection.windows_injector import WindowsInjector
from voicebridge.logging_setup import get_logger
from voicebridge.platform.detector import Platform, detect_platform
from voicebridge.platform.permissions import (
    ensure_accessibility,
    ensure_microphone,
    macos_permission_report,
    missing_permission_message,
)
from voicebridge.translation import create_provider
from voicebridge.translation.base import TranslationProvider
from voicebridge.ui.settings_window import show_settings
from voicebridge.ui.tray import TrayIcon

log = get_logger(__name__)


def _build_translator(settings) -> TranslationProvider | None:
    return create_provider(settings.translation_provider, settings)


class Watchdog:
    def __init__(
        self,
        on_stall: Callable[[], None],
        stall_seconds: float = 60.0,
        check_seconds: float = 5.0,
    ) -> None:
        self.on_stall = on_stall
        self.stall_seconds = stall_seconds
        self.check_seconds = check_seconds
        self._heartbeat = time.monotonic()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def beat(self) -> None:
        self._heartbeat = time.monotonic()

    def start(self) -> None:
        self.beat()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        thread = self._thread
        if thread is not None and thread.is_alive() and thread is not threading.current_thread():
            thread.join(timeout=max(1.0, self.check_seconds + 1.0))

    def _run(self) -> None:
        while not self._stop.wait(self.check_seconds):
            if time.monotonic() - self._heartbeat > self.stall_seconds:
                log.warning("orchestrator_stalled", stall_seconds=self.stall_seconds)
                self.beat()
                self.on_stall()


def _build_injector():
    p = detect_platform()
    if p in (Platform.MACOS_INTEL, Platform.MACOS_APPLE_SILICON):
        return MacOSInjector()
    if p is Platform.WINDOWS:
        return WindowsInjector()
    raise RuntimeError(f"unsupported platform: {p}")


def _build_context():
    p = detect_platform()
    if p in (Platform.MACOS_INTEL, Platform.MACOS_APPLE_SILICON):
        return MacOSContextProvider()
    if p is Platform.WINDOWS:
        return WindowsContextProvider()
    raise RuntimeError(f"unsupported platform: {p}")


def run_app() -> None:
    settings = load_settings()
    if not ensure_microphone():
        log.warning("microphone_unavailable")
    macos = detect_platform() in (Platform.MACOS_INTEL, Platform.MACOS_APPLE_SILICON)
    permission_message = ""
    if macos:
        permission_message = missing_permission_message(macos_permission_report())
        if permission_message:
            log.warning("macos_permissions_missing", detail=permission_message)
            _show_permission_dialog(permission_message)
    elif not ensure_accessibility():
        log.warning("accessibility_not_granted")

    capture = AudioCapture(
        sample_rate=16000,
        block_size=512,
        device=settings.audio_device,
    )
    vad = VoiceActivityDetector(
        sample_rate=16000,
        silence_seconds=settings.silence_seconds,
    )
    asr = ASREngine(
        model_path=Path(settings.asr_model_path) if settings.asr_model_path else None,
    )
    lid = LanguageIdentifier()
    translator = _build_translator(settings)
    pipeline = Pipeline(asr=asr, lid=lid, translator=translator)
    injector = _build_injector()
    context = _build_context()
    orchestrator = Orchestrator(
        capture=capture,
        vad=vad,
        pipeline=pipeline,
        injector=injector,
        context=context,
        config=OrchestratorConfig(
            preview_enabled=settings.preview_enabled,
            auto_inject=settings.auto_inject,
        ),
    )

    loop = asyncio.new_event_loop()
    loop_thread = threading.Thread(target=loop.run_forever, daemon=True)
    loop_thread.start()
    started_holder: dict[str, concurrent.futures.Future] = {}

    def restart_orchestrator() -> None:
        capture.stop()
        orchestrator.request_cancel()

        def _recover() -> None:
            orchestrator.recover_from_stall()
            current = started_holder.get("task")
            if current is None or current.done():
                started_holder["task"] = asyncio.run_coroutine_threadsafe(
                    orchestrator.start(),
                    loop,
                )
            watchdog.beat()

        loop.call_soon_threadsafe(_recover)

    watchdog = Watchdog(on_stall=restart_orchestrator)

    def heartbeat() -> None:
        watchdog.beat()
        loop.call_later(10.0, heartbeat)

    loop.call_soon_threadsafe(heartbeat)
    watchdog.start()

    def trigger() -> None:
        asyncio.run_coroutine_threadsafe(
            orchestrator.submit(Event(type=EventType.TRIGGER)),
            loop,
        )

    def open_settings() -> None:
        thread = threading.Thread(target=show_settings, daemon=True)
        thread.start()

    def quit_app() -> None:
        asyncio.run_coroutine_threadsafe(orchestrator.stop(), loop)

    hotkeys = HotkeyManager(settings.hotkey, trigger)
    hotkeys.start()

    tray = TrayIcon(
        on_trigger=trigger,
        on_settings=open_settings,
        on_quit=quit_app,
    )
    tray.start()
    if permission_message:
        tray.notify("VoiceBridge permissions", permission_message)

    def warmup_models() -> None:
        try:
            pipeline.warmup()
            log.info("models_warmed")
        except Exception as exc:
            log.warning("model_warmup_failed", error=str(exc))

    threading.Thread(target=warmup_models, daemon=True).start()

    started_holder["task"] = asyncio.run_coroutine_threadsafe(orchestrator.start(), loop)
    try:
        while True:
            current = started_holder.get("task")
            if current is not None and current.done() and not orchestrator._running:
                break
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        watchdog.stop()
        hotkeys.stop()
        tray.stop()
        with contextlib.suppress(Exception):
            asyncio.run_coroutine_threadsafe(orchestrator.stop(), loop).result(timeout=2)
        capture.stop()
        loop.call_soon_threadsafe(loop.stop)
        loop_thread.join(timeout=2)


def _show_permission_dialog(message: str) -> None:
    try:
        import tkinter as tk
        from tkinter import messagebox

        root = tk.Tk()
        root.withdraw()
        messagebox.showwarning("VoiceBridge permissions", message)
        root.destroy()
    except Exception as exc:
        log.warning("permission_dialog_failed", error=str(exc))


def run_settings_window() -> None:
    show_settings()
