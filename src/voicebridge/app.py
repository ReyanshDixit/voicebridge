import asyncio
import concurrent.futures
import contextlib
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from voicebridge.asr.factory import create_asr_engine, resolve_asr_backend
from voicebridge.asr.language_id import LanguageIdentifier
from voicebridge.audio.capture import AudioCapture
from voicebridge.audio.vad import VoiceActivityDetector
from voicebridge.config import load_settings, save_settings
from voicebridge.context.linux_context import LinuxContextProvider
from voicebridge.context.macos_context import MacOSContextProvider
from voicebridge.context.windows_context import WindowsContextProvider
from voicebridge.core.events import Event, EventType
from voicebridge.core.orchestrator import Orchestrator, OrchestratorConfig
from voicebridge.core.pipeline import Pipeline
from voicebridge.core.state_machine import State
from voicebridge.focus.controller import FocusController
from voicebridge.focus.factory import create_focus_detector
from voicebridge.hotkeys.manager import HotkeyManager
from voicebridge.injection.guard import GuardedInjector
from voicebridge.injection.linux_injector import LinuxInjector
from voicebridge.injection.macos_injector import MacOSInjector
from voicebridge.injection.windows_injector import WindowsInjector
from voicebridge.logging_setup import get_logger
from voicebridge.platform.detector import Platform, detect_platform
from voicebridge.platform.instance_lock import InstanceLock
from voicebridge.platform.permissions import (
    ensure_accessibility,
    ensure_microphone,
    macos_permission_report,
    missing_permission_message,
)
from voicebridge.translation import create_provider
from voicebridge.translation.base import TranslationProvider
from voicebridge.ui.avatar import FloatingAvatar
from voicebridge.ui.avatar_state import avatar_state_from_runtime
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
                log.warning("component_stalled", stall_seconds=self.stall_seconds)
                self.beat()
                self.on_stall()


def _build_injector():
    platform = detect_platform()
    if platform in (Platform.MACOS_INTEL, Platform.MACOS_APPLE_SILICON):
        return MacOSInjector()
    if platform is Platform.WINDOWS:
        return WindowsInjector()
    if platform is Platform.LINUX:
        return LinuxInjector()
    raise RuntimeError(f"unsupported platform: {platform}")


def _build_context():
    platform = detect_platform()
    if platform in (Platform.MACOS_INTEL, Platform.MACOS_APPLE_SILICON):
        return MacOSContextProvider()
    if platform is Platform.WINDOWS:
        return WindowsContextProvider()
    if platform is Platform.LINUX:
        return LinuxContextProvider()
    raise RuntimeError(f"unsupported platform: {platform}")


def run_app() -> None:
    lock = InstanceLock()
    if not lock.acquire():
        log.error("voicebridge_already_running")
        return
    try:
        _run_app_locked()
    finally:
        lock.release()


def _run_app_locked() -> None:
    settings = load_settings()
    if not ensure_microphone():
        log.warning("microphone_unavailable")
    macos = detect_platform() in (Platform.MACOS_INTEL, Platform.MACOS_APPLE_SILICON)
    permission_message = ""
    if macos:
        permission_message = missing_permission_message(macos_permission_report())
        if permission_message:
            log.warning("macos_permissions_missing", detail=permission_message)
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
    backend = resolve_asr_backend(
        settings.asr_backend,
        settings.source_language_override,
        settings.source_languages,
    )
    asr = create_asr_engine(
        backend=backend,
        model_path=Path(settings.asr_model_path) if settings.asr_model_path else None,
        language=settings.source_language_override,
        source_languages=settings.source_languages,
    )
    lid = LanguageIdentifier(
        backend=backend,
        allowed_languages=settings.constrained_source_languages(),
    )
    translator = _build_translator(settings)
    pipeline = Pipeline(asr=asr, lid=lid, translator=translator)
    detector = create_focus_detector(settings.focus_allowlist)
    injector = GuardedInjector(_build_injector(), detector)
    context = _build_context()
    runtime: dict[str, bool | str] = {
        "enabled": bool(settings.enabled),
        "pipeline": "idle",
        "error": False,
    }

    avatar_holder: dict[str, FloatingAvatar] = {}

    def refresh_avatar() -> None:
        avatar = avatar_holder.get("avatar")
        if avatar is None:
            return
        avatar.set_state(
            avatar_state_from_runtime(
                bool(runtime["enabled"]),
                str(runtime["pipeline"]),
                error=bool(runtime["error"]),
            )
        )

    def on_partial(text: str) -> None:
        avatar = avatar_holder.get("avatar")
        if avatar is not None:
            avatar.set_partial(text)

    def on_state(state: State) -> None:
        runtime["pipeline"] = state.value
        runtime["error"] = state is State.ERROR
        refresh_avatar()

    orchestrator = Orchestrator(
        capture=capture,
        vad=vad,
        pipeline=pipeline,
        injector=injector,
        context=context,
        config=OrchestratorConfig(
            preview_enabled=settings.preview_enabled,
            auto_inject=settings.auto_inject,
            require_focus=True,
        ),
        focus_detector=detector,
        on_partial=on_partial,
        on_state=on_state,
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

    def cancel() -> None:
        asyncio.run_coroutine_threadsafe(
            orchestrator.submit(Event(type=EventType.CANCEL)),
            loop,
        )

    def persist_enabled(enabled: bool) -> None:
        current = load_settings()
        current.enabled = enabled
        save_settings(current)
        runtime["enabled"] = enabled
        refresh_avatar()

    def toggle_enabled() -> None:
        persist_enabled(not runtime["enabled"])
        if not runtime["enabled"]:
            cancel()

    def set_language(code: str) -> None:
        current = load_settings()
        current.target_language = code
        save_settings(current)

    def remember_position(x: int, y: int) -> None:
        current = load_settings()
        current.avatar_x = x
        current.avatar_y = y
        save_settings(current)

    def open_settings() -> None:
        from voicebridge.ui.dispatch import call_on_ui

        avatar = avatar_holder.get("avatar")
        if avatar is not None:
            avatar.schedule(show_settings)
            return
        call_on_ui(show_settings)

    def quit_app() -> None:
        asyncio.run_coroutine_threadsafe(orchestrator.stop(), loop)

    def on_listen(_target) -> None:
        if not runtime["enabled"]:
            return
        if orchestrator.busy:
            return
        trigger()

    def on_idle() -> None:
        if orchestrator.busy:
            cancel()

    hotkeys = HotkeyManager(settings.hotkey, trigger)
    hotkeys.start()

    tray = TrayIcon(
        on_trigger=trigger,
        on_settings=open_settings,
        on_quit=quit_app,
    )
    if not macos:
        tray.start()
        if permission_message:
            tray.notify("VoiceBridge permissions", permission_message)

    avatar_cls: type[Any] = FloatingAvatar
    if macos:
        from voicebridge.ui.macos_ui import MacOSAvatar

        avatar_cls = MacOSAvatar
    avatar = avatar_cls(
        on_toggle=toggle_enabled,
        on_settings=open_settings,
        on_language=set_language,
        on_quit=quit_app,
        favorites=list(settings.favorite_languages),
        x=settings.avatar_x,
        y=settings.avatar_y,
        on_move=remember_position,
    )
    avatar_holder["avatar"] = avatar
    refresh_avatar()
    if macos and permission_message:
        avatar.schedule(lambda: _show_permission_dialog(permission_message))

    focus = FocusController(
        detector=detector,
        on_listen=on_listen,
        on_idle=on_idle,
        poll_ms=settings.focus_poll_ms,
        heartbeat=watchdog.beat,
    )
    focus.start()

    def warmup_models() -> None:
        try:
            pipeline.warmup()
            log.info("models_warmed")
        except Exception as exc:
            log.warning("model_warmup_failed", error=str(exc))

    threading.Thread(target=warmup_models, daemon=True).start()

    started_holder["task"] = asyncio.run_coroutine_threadsafe(orchestrator.start(), loop)

    def should_stop() -> bool:
        current = started_holder.get("task")
        latest = load_settings()
        runtime["enabled"] = bool(latest.enabled)
        refresh_avatar()
        return bool(current is not None and current.done() and not orchestrator._running)

    try:
        avatar.run_forever(should_stop)
    except KeyboardInterrupt:
        pass
    finally:
        watchdog.stop()
        focus.stop()
        hotkeys.stop()
        tray.stop()
        avatar.stop()
        with contextlib.suppress(Exception):
            asyncio.run_coroutine_threadsafe(orchestrator.stop(), loop).result(timeout=2)
        capture.stop()
        loop.call_soon_threadsafe(loop.stop)
        loop_thread.join(timeout=2)


def _show_permission_dialog(message: str) -> None:
    import sys

    macos = sys.platform == "darwin" or detect_platform() in (
        Platform.MACOS_INTEL,
        Platform.MACOS_APPLE_SILICON,
    )
    if macos:
        try:
            from voicebridge.ui.macos_ui import show_permission_onboarding

            show_permission_onboarding()
            return
        except Exception as exc:
            log.warning("permission_dialog_failed", error=str(exc))
            return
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
