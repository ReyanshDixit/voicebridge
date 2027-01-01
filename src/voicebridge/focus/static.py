from voicebridge.focus.base import FocusDetector, FocusTarget


class StaticFocusDetector(FocusDetector):
    def __init__(self, target: FocusTarget | None = None) -> None:
        self.target = target or FocusTarget()

    def snapshot(self) -> FocusTarget:
        return self.target

    def set_target(self, target: FocusTarget) -> None:
        self.target = target
