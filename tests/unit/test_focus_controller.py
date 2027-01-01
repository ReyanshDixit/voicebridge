import time

from voicebridge.focus.base import FocusTarget
from voicebridge.focus.controller import FocusController
from voicebridge.focus.static import StaticFocusDetector
from voicebridge.settings.schema import Settings


def test_focus_controller_starts_and_stops_listening(monkeypatch) -> None:
    settings = Settings(enabled=True)
    monkeypatch.setattr("voicebridge.focus.controller.load_settings", lambda: settings)
    detector = StaticFocusDetector(
        FocusTarget(editable=True, app_name="Telegram", element_id="box")
    )
    events: list[str] = []
    controller = FocusController(
        detector=detector,
        on_listen=lambda target: events.append("listen"),
        on_idle=lambda: events.append("idle"),
        poll_ms=150,
    )
    controller.start()
    time.sleep(0.35)
    detector.set_target(FocusTarget(editable=False, app_name="Desktop"))
    time.sleep(0.35)
    controller.stop()
    assert "listen" in events
    assert "idle" in events


def test_focus_controller_stays_idle_when_off(monkeypatch) -> None:
    settings = Settings(enabled=False)
    monkeypatch.setattr("voicebridge.focus.controller.load_settings", lambda: settings)
    detector = StaticFocusDetector(FocusTarget(editable=True, app_name="Telegram"))
    events: list[str] = []
    controller = FocusController(
        detector=detector,
        on_listen=lambda target: events.append("listen"),
        on_idle=lambda: events.append("idle"),
        poll_ms=150,
    )
    controller.start()
    time.sleep(0.3)
    controller.stop()
    assert events == []
