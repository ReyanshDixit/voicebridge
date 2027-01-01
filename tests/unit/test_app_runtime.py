import asyncio
from types import SimpleNamespace

from voicebridge.app import Watchdog, _build_context, _build_injector, _build_translator
from voicebridge.context.linux_context import LinuxContextProvider
from voicebridge.injection.linux_injector import LinuxInjector
from voicebridge.platform.detector import Platform
from voicebridge.settings.schema import Settings


def test_build_linux_platform_helpers(monkeypatch) -> None:
    monkeypatch.setattr("voicebridge.app.detect_platform", lambda: Platform.LINUX)
    assert isinstance(_build_injector(), LinuxInjector)
    assert isinstance(_build_context(), LinuxContextProvider)


def test_build_translator_unknown_provider() -> None:
    settings = Settings(translation_provider="missing")
    assert _build_translator(settings) is None


def test_watchdog_stop_without_start() -> None:
    watchdog = Watchdog(on_stall=lambda: None)
    watchdog.stop()
    watchdog.beat()


def test_run_app_starts_and_stops(monkeypatch) -> None:
    events = {"stopped": False}

    class FakeCapture:
        sample_rate = 16000
        block_size = 512

        def __init__(self, **kwargs) -> None:
            self.kwargs = kwargs

        def stop(self) -> None:
            events["stopped"] = True

    class FakeAvatar:
        def __init__(self, **kwargs) -> None:
            self.kwargs = kwargs

        def set_state(self, state) -> None:
            return None

        def set_partial(self, text: str) -> None:
            return None

        def run_forever(self, should_stop=None) -> None:
            if should_stop is not None:
                should_stop()

        def stop(self) -> None:
            return None

    class FakeTray:
        def __init__(self, **kwargs) -> None:
            return None

        def start(self) -> None:
            return None

        def notify(self, title, message) -> None:
            return None

        def stop(self) -> None:
            return None

    class FakeHotkeys:
        def __init__(self, hotkey, callback) -> None:
            self.callback = callback

        def start(self) -> None:
            return None

        def stop(self) -> None:
            return None

    class FakeFocus:
        def __init__(self, **kwargs) -> None:
            return None

        def start(self) -> None:
            return None

        def stop(self) -> None:
            return None

    class FakePipeline:
        def __init__(self, **kwargs) -> None:
            return None

        def warmup(self) -> None:
            return None

    class FakeOrchestrator:
        def __init__(self, **kwargs) -> None:
            self._running = False
            self.busy = False

        async def start(self) -> None:
            self._running = True
            self._running = False

        async def stop(self) -> None:
            self._running = False

        async def submit(self, event) -> None:
            return None

        def request_cancel(self) -> None:
            return None

        def recover_from_stall(self) -> None:
            return None

    monkeypatch.setattr("voicebridge.app.ensure_microphone", lambda: True)
    monkeypatch.setattr("voicebridge.app.detect_platform", lambda: Platform.LINUX)
    monkeypatch.setattr("voicebridge.app.ensure_accessibility", lambda: True)
    monkeypatch.setattr("voicebridge.app.AudioCapture", FakeCapture)
    monkeypatch.setattr("voicebridge.app.create_asr_engine", lambda **kwargs: SimpleNamespace())
    monkeypatch.setattr("voicebridge.app.LanguageIdentifier", lambda **kwargs: SimpleNamespace())
    monkeypatch.setattr("voicebridge.app._build_translator", lambda settings: None)
    monkeypatch.setattr("voicebridge.app.Pipeline", FakePipeline)
    monkeypatch.setattr(
        "voicebridge.app.create_focus_detector", lambda allowlist: SimpleNamespace()
    )
    monkeypatch.setattr(
        "voicebridge.app.GuardedInjector",
        lambda inner, detector: SimpleNamespace(),
    )
    monkeypatch.setattr("voicebridge.app._build_injector", lambda: SimpleNamespace())
    monkeypatch.setattr("voicebridge.app._build_context", lambda: SimpleNamespace())
    monkeypatch.setattr("voicebridge.app.Orchestrator", FakeOrchestrator)
    monkeypatch.setattr("voicebridge.app.HotkeyManager", FakeHotkeys)
    monkeypatch.setattr("voicebridge.app.TrayIcon", FakeTray)
    monkeypatch.setattr("voicebridge.app.FloatingAvatar", FakeAvatar)
    monkeypatch.setattr("voicebridge.app.FocusController", FakeFocus)
    monkeypatch.setattr("voicebridge.app.load_settings", lambda: Settings())
    from voicebridge.app import run_app

    run_app()
    assert events["stopped"] is True
    asyncio.get_event_loop_policy()


def test_run_app_macos_wiring_skips_pystray(monkeypatch) -> None:
    events = {"stopped": False, "scheduled": False, "tray_started": False}

    class FakeCapture:
        sample_rate = 16000
        block_size = 512

        def __init__(self, **kwargs) -> None:
            self.kwargs = kwargs

        def stop(self) -> None:
            events["stopped"] = True

    class FakeAvatar:
        def __init__(self, **kwargs) -> None:
            self.kwargs = kwargs

        def set_state(self, state) -> None:
            return None

        def set_partial(self, text: str) -> None:
            return None

        def schedule(self, callback) -> None:
            events["scheduled"] = True
            callback()

        def run_forever(self, should_stop=None) -> None:
            self.kwargs["on_toggle"]()
            self.kwargs["on_language"]("hi")
            self.kwargs["on_move"](12, 24)
            self.kwargs["on_settings"]()
            self.kwargs["on_quit"]()
            if should_stop is not None:
                should_stop()

        def stop(self) -> None:
            return None

    class FakeTray:
        def __init__(self, **kwargs) -> None:
            return None

        def start(self) -> None:
            events["tray_started"] = True

        def notify(self, title, message) -> None:
            return None

        def stop(self) -> None:
            return None

    class FakeHotkeys:
        def __init__(self, hotkey, callback) -> None:
            self.callback = callback

        def start(self) -> None:
            return None

        def stop(self) -> None:
            return None

    class FakeFocus:
        def __init__(self, **kwargs) -> None:
            return None

        def start(self) -> None:
            return None

        def stop(self) -> None:
            return None

    class FakePipeline:
        def __init__(self, **kwargs) -> None:
            return None

        def warmup(self) -> None:
            return None

    class FakeOrchestrator:
        def __init__(self, **kwargs) -> None:
            self._running = False
            self.busy = False
            self.on_partial = kwargs.get("on_partial")
            self.on_state = kwargs.get("on_state")

        async def start(self) -> None:
            self._running = True
            if self.on_partial is not None:
                self.on_partial("partial")
            if self.on_state is not None:
                from voicebridge.core.state_machine import State

                self.on_state(State.LISTENING)
            self._running = False

        async def stop(self) -> None:
            self._running = False

        async def submit(self, event) -> None:
            return None

        def request_cancel(self) -> None:
            return None

        def recover_from_stall(self) -> None:
            return None

    monkeypatch.setattr("voicebridge.app.ensure_microphone", lambda: False)
    monkeypatch.setattr("voicebridge.app.detect_platform", lambda: Platform.MACOS_APPLE_SILICON)
    monkeypatch.setattr(
        "voicebridge.app.macos_permission_report",
        lambda: [],
    )
    monkeypatch.setattr(
        "voicebridge.app.missing_permission_message",
        lambda statuses: "need permissions",
    )
    monkeypatch.setattr("voicebridge.app.AudioCapture", FakeCapture)
    monkeypatch.setattr("voicebridge.app.create_asr_engine", lambda **kwargs: SimpleNamespace())
    monkeypatch.setattr("voicebridge.app.LanguageIdentifier", lambda **kwargs: SimpleNamespace())
    monkeypatch.setattr("voicebridge.app._build_translator", lambda settings: None)
    monkeypatch.setattr("voicebridge.app.Pipeline", FakePipeline)
    monkeypatch.setattr(
        "voicebridge.app.create_focus_detector", lambda allowlist: SimpleNamespace()
    )
    monkeypatch.setattr(
        "voicebridge.app.GuardedInjector",
        lambda inner, detector: SimpleNamespace(),
    )
    monkeypatch.setattr("voicebridge.app._build_injector", lambda: SimpleNamespace())
    monkeypatch.setattr("voicebridge.app._build_context", lambda: SimpleNamespace())
    monkeypatch.setattr("voicebridge.app.Orchestrator", FakeOrchestrator)
    monkeypatch.setattr("voicebridge.app.HotkeyManager", FakeHotkeys)
    monkeypatch.setattr("voicebridge.app.TrayIcon", FakeTray)
    monkeypatch.setattr("voicebridge.app.FocusController", FakeFocus)
    monkeypatch.setattr("voicebridge.app.load_settings", lambda: Settings())
    monkeypatch.setattr("voicebridge.app._show_permission_dialog", lambda message: None)
    monkeypatch.setattr("voicebridge.ui.macos_ui.MacOSAvatar", FakeAvatar)
    monkeypatch.setattr("voicebridge.app.save_settings", lambda settings: None)
    monkeypatch.setattr("voicebridge.app.show_settings", lambda: None)
    from voicebridge.app import run_app

    run_app()
    assert events["stopped"] is True
    assert events["tray_started"] is False
    assert events["scheduled"] is True


def test_run_app_passes_source_languages_into_asr(monkeypatch) -> None:
    captured: dict[str, object] = {}

    class FakeCapture:
        sample_rate = 16000
        block_size = 512

        def __init__(self, **kwargs) -> None:
            self.kwargs = kwargs

        def stop(self) -> None:
            return None

    class FakeAvatar:
        def __init__(self, **kwargs) -> None:
            return None

        def set_state(self, state) -> None:
            return None

        def set_partial(self, text: str) -> None:
            return None

        def run_forever(self, should_stop=None) -> None:
            if should_stop is not None:
                should_stop()

        def stop(self) -> None:
            return None

    class FakeTray:
        def __init__(self, **kwargs) -> None:
            return None

        def start(self) -> None:
            return None

        def notify(self, title, message) -> None:
            return None

        def stop(self) -> None:
            return None

    class FakeHotkeys:
        def __init__(self, hotkey, callback) -> None:
            return None

        def start(self) -> None:
            return None

        def stop(self) -> None:
            return None

    class FakeFocus:
        def __init__(self, **kwargs) -> None:
            return None

        def start(self) -> None:
            return None

        def stop(self) -> None:
            return None

    class FakePipeline:
        def __init__(self, **kwargs) -> None:
            captured["pipeline"] = kwargs

        def warmup(self) -> None:
            return None

    class FakeOrchestrator:
        def __init__(self, **kwargs) -> None:
            self._running = False
            self.busy = False

        async def start(self) -> None:
            self._running = True
            self._running = False

        async def stop(self) -> None:
            self._running = False

        async def submit(self, event) -> None:
            return None

        def request_cancel(self) -> None:
            return None

        def recover_from_stall(self) -> None:
            return None

    def fake_resolve(requested, source_language=None, source_languages=None):
        captured["resolve"] = (requested, source_language, tuple(source_languages or ()))
        return "tinyasr"

    def fake_create(**kwargs):
        captured["asr"] = kwargs
        return SimpleNamespace()

    def fake_lid(**kwargs):
        captured["lid"] = kwargs
        return SimpleNamespace()

    settings = Settings(
        source_languages=["en", "hi"],
        source_language_override=None,
        asr_backend="auto",
    )
    monkeypatch.setattr("voicebridge.app.ensure_microphone", lambda: True)
    monkeypatch.setattr("voicebridge.app.detect_platform", lambda: Platform.LINUX)
    monkeypatch.setattr("voicebridge.app.ensure_accessibility", lambda: True)
    monkeypatch.setattr("voicebridge.app.AudioCapture", FakeCapture)
    monkeypatch.setattr("voicebridge.app.resolve_asr_backend", fake_resolve)
    monkeypatch.setattr("voicebridge.app.create_asr_engine", fake_create)
    monkeypatch.setattr("voicebridge.app.LanguageIdentifier", fake_lid)
    monkeypatch.setattr("voicebridge.app._build_translator", lambda settings: None)
    monkeypatch.setattr("voicebridge.app.Pipeline", FakePipeline)
    monkeypatch.setattr(
        "voicebridge.app.create_focus_detector", lambda allowlist: SimpleNamespace()
    )
    monkeypatch.setattr(
        "voicebridge.app.GuardedInjector",
        lambda inner, detector: SimpleNamespace(),
    )
    monkeypatch.setattr("voicebridge.app._build_injector", lambda: SimpleNamespace())
    monkeypatch.setattr("voicebridge.app._build_context", lambda: SimpleNamespace())
    monkeypatch.setattr("voicebridge.app.Orchestrator", FakeOrchestrator)
    monkeypatch.setattr("voicebridge.app.HotkeyManager", FakeHotkeys)
    monkeypatch.setattr("voicebridge.app.TrayIcon", FakeTray)
    monkeypatch.setattr("voicebridge.app.FloatingAvatar", FakeAvatar)
    monkeypatch.setattr("voicebridge.app.FocusController", FakeFocus)
    monkeypatch.setattr("voicebridge.app.load_settings", lambda: settings)
    from voicebridge.app import run_app

    run_app()
    assert captured["resolve"] == ("auto", None, ("en", "hi"))
    assert captured["asr"]["source_languages"] == ["en", "hi"]
    assert captured["asr"]["language"] is None
    assert captured["lid"]["allowed_languages"] == ("en", "hi")
