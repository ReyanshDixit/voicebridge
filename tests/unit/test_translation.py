from voicebridge.translation.base import TranslationProvider


class MockProvider(TranslationProvider):
    def translate(self, text, source, target):
        return f"{source}->{target}:{text}"


def test_provider_contract():
    provider = MockProvider()
    assert provider.translate("hi", "en", "hi") == "en->hi:hi"


def test_supports_language_default():
    provider = MockProvider()
    assert provider.supports_language("en") is True
