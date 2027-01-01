import importlib
from collections.abc import Callable
from typing import Any

from voicebridge.logging_setup import get_logger
from voicebridge.translation.api_provider import APIProvider
from voicebridge.translation.argos_provider import ArgosProvider
from voicebridge.translation.base import TranslationProvider
from voicebridge.translation.nllb_provider import NLLBProvider

log = get_logger(__name__)

ProviderFactory = Callable[[Any], TranslationProvider | None]


def _argos_factory(settings: Any) -> TranslationProvider | None:
    try:
        importlib.import_module("argostranslate")
    except ImportError:
        log.warning(
            "translation_provider_unavailable",
            provider="argos",
            hint="argostranslate not installed. Run: pip install argostranslate",
        )
        return None
    return ArgosProvider()


def _nllb_factory(settings: Any) -> TranslationProvider | None:
    return NLLBProvider()


def _api_factory(settings: Any) -> TranslationProvider | None:
    endpoint = getattr(settings, "api_endpoint", "")
    if not endpoint:
        log.warning("api_provider_no_endpoint")
        return None
    return APIProvider(endpoint, getattr(settings, "api_key", "") or None)


PROVIDER_FACTORIES: dict[str, ProviderFactory] = {
    "argos": _argos_factory,
    "nllb": _nllb_factory,
    "api": _api_factory,
}


def register_provider(name: str, factory: ProviderFactory) -> None:
    PROVIDER_FACTORIES[name.lower()] = factory


def create_provider(name: str, settings: Any = None) -> TranslationProvider | None:
    factory = PROVIDER_FACTORIES.get(name.lower())
    if factory is None:
        log.warning("unknown_translation_provider", provider=name)
        return None
    return factory(settings)


__all__ = [
    "APIProvider",
    "ArgosProvider",
    "NLLBProvider",
    "PROVIDER_FACTORIES",
    "ProviderFactory",
    "TranslationProvider",
    "create_provider",
    "register_provider",
]
