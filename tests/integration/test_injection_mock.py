from voicebridge.context.base import Context
from voicebridge.injection.base import TextInjector


class RecordingInjector(TextInjector):
    def __init__(self):
        self.calls = []

    def inject(self, text, context):
        self.calls.append((text, context))


def test_injector_contract():
    injector = RecordingInjector()
    injector.inject("hello", Context(window_title="Test"))
    assert len(injector.calls) == 1
    assert injector.calls[0][0] == "hello"
