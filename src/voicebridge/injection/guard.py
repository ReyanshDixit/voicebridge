from voicebridge.context.base import Context
from voicebridge.focus.base import FocusDetector, FocusTarget
from voicebridge.focus.gating import should_inject
from voicebridge.injection.base import TextInjector
from voicebridge.logging_setup import get_logger

log = get_logger(__name__)


class GuardedInjector(TextInjector):
    def __init__(self, inner: TextInjector, detector: FocusDetector) -> None:
        self.inner = inner
        self.detector = detector
        self.expected: FocusTarget | None = None
        self.last_skip_reason = ""

    def arm(self, target: FocusTarget) -> None:
        self.expected = target
        self.last_skip_reason = ""

    def inject(self, text: str, context: Context) -> None:
        current = self.detector.snapshot()
        if current.secure:
            self.last_skip_reason = "secure_field"
            log.info("injection_skipped_secure_field")
            return
        if not should_inject(current, self.expected):
            self.last_skip_reason = "target_changed"
            log.info("injection_skipped_target_changed")
            return
        self.inner.inject(text, context)
