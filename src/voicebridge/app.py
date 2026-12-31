import asyncio
import threading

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
from voicebridge.platform.permissions import ensure_accessibility, ensure_microphone
from voicebridge.translation.api_provider import APIProvider
from voicebridge.translation.argos_provider import ArgosProvider
from voicebridge.translation.base import TranslationProvider
from voicebridge.translation.nllb_provider import NLLBProvider
from voicebridge.ui.settings_window import show_settings
from voicebridge.ui.tray import TrayIcon


log = get_logger(__name__)


def _build_translator(settings) -> TranslationProvider | None:
    provider = settings.translation_provider.lower()
    if provider == "argos":
        return ArgosProvider()
    if provider == "nllb":
        return NLLBProvider()
    if provider == "api":
        if not settings.api_endpoint:
            log.warning("api_provider_no_endpoint")
            return None
        return APIProvider(settings.api_endpoint, settings.api_key or None)
    log.warning("unknown_translation_provider", provider=provider)
    return None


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
    if detect_platform() in (Platform.MACOS_INTEL, Platform.MACOS_APPLE_SILICON):
        if not ensure_accessibility():
            log.warning("accessibility_not_granted")

    capture = AudioCapture(
        sample_rate=16000,
        block_size=512,
        device=settings.audio_device,
    )
    vad = VoiceActivityDetector(sample_rate=16000)
    asr = ASREngine(
        model_path=settings.asr_model_path or None,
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

    try:
        loop.run_until_complete(orchestrator.start())
    except KeyboardInterrupt:
        pass
    finally:
        hotkeys.stop()
        tray.stop()
        capture.stop()
        loop.call_soon_threadsafe(loop.stop)


def run_settings_window() -> None:
    show_settings()
