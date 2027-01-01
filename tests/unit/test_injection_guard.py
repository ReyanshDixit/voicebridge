from voicebridge.context.base import Context
from voicebridge.focus.base import FocusTarget
from voicebridge.focus.static import StaticFocusDetector
from voicebridge.injection.guard import GuardedInjector


class RecordingInjector:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def inject(self, text: str, context: Context) -> None:
        self.calls.append(text)


def test_injection_proceeds_when_target_unchanged() -> None:
    target = FocusTarget(editable=True, app_name="Telegram", element_id="box", pid=9)
    detector = StaticFocusDetector(target)
    inner = RecordingInjector()
    guard = GuardedInjector(inner, detector)
    guard.arm(target)
    guard.inject("My name is reyansh", Context())
    assert inner.calls == ["My name is reyansh"]
    assert guard.last_skip_reason == ""


def test_injection_skipped_when_target_changes() -> None:
    original = FocusTarget(editable=True, app_name="Telegram", element_id="box", pid=9)
    moved = FocusTarget(editable=True, app_name="Notes", element_id="other", pid=11)
    detector = StaticFocusDetector(moved)
    inner = RecordingInjector()
    guard = GuardedInjector(inner, detector)
    guard.arm(original)
    guard.inject("My name is reyansh", Context())
    assert inner.calls == []
    assert guard.last_skip_reason == "target_changed"


def test_injection_skipped_for_secure_field() -> None:
    original = FocusTarget(editable=True, app_name="Telegram", element_id="box", pid=9)
    secure = FocusTarget(editable=False, secure=True, app_name="Telegram", element_id="pwd", pid=9)
    detector = StaticFocusDetector(secure)
    inner = RecordingInjector()
    guard = GuardedInjector(inner, detector)
    guard.arm(original)
    guard.inject("secret", Context())
    assert inner.calls == []
    assert guard.last_skip_reason == "secure_field"
