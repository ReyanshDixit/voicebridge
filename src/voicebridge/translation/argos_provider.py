import os
import threading
from typing import Any

from voicebridge.logging_setup import get_logger
from voicebridge.translation.argos_runtime import (
    get_argos_engine,
    install_argosmodel,
    install_stanza_stub,
)
from voicebridge.translation.base import TranslationProvider
from voicebridge.translation.quality import (
    has_translation_artifacts,
    normalize_source_text,
)

log = get_logger(__name__)

SAFE_CHUNK_TYPE = "MINISBD"


def configure_argos_runtime() -> None:
    os.environ["ARGOS_CHUNK_TYPE"] = SAFE_CHUNK_TYPE
    os.environ.setdefault("ARGOS_STANZA_AVAILABLE", "false")
    install_stanza_stub()
    try:
        import argostranslate.settings as settings

        chunk_enum = getattr(settings, "ChunkType", None)
        if chunk_enum is not None and hasattr(chunk_enum, "MINISBD"):
            settings.chunk_type = chunk_enum.MINISBD
        elif hasattr(settings, "chunk_type"):
            settings.chunk_type = SAFE_CHUNK_TYPE
    except Exception:
        return


class _EngineAdapter:
    def __init__(self) -> None:
        self._engine = get_argos_engine()

    def translate(self, text: str, source: str, target: str) -> str:
        return self._engine.translate(text, source, target)


class ArgosProvider(TranslationProvider):
    def __init__(self, allow_download: bool = False) -> None:
        self.allow_download = allow_download
        self._loaded = False
        self._argos: Any = None
        self._packages: Any = None
        self._lock = threading.Lock()
        self._warmed = False

    def _ensure(self) -> None:
        if self._loaded:
            return
        configure_argos_runtime()
        try:
            import argostranslate.package as ap

            self._argos = _EngineAdapter()
            self._packages = ap
            self._loaded = True
        except ImportError as exc:
            raise RuntimeError("argostranslate not installed") from exc

    def warmup(self, source_language: str = "en", target_language: str = "hi") -> None:
        with self._lock:
            self._ensure()
            if self._warmed:
                return
            try:
                self._ensure_package(source_language, target_language)
                self._argos.translate("hello", source_language, target_language)
            except Exception as exc:
                log.warning("argos_warmup_skipped", error=str(exc))
            self._warmed = True

    def translate(self, text: str, source_language: str, target_language: str) -> str:
        source = normalize_source_text(text)
        if not source:
            return ""
        with self._lock:
            self._ensure()
            self._ensure_package(source_language, target_language)
            translated = str(self._argos.translate(source, source_language, target_language))
            if has_translation_artifacts(translated):
                log.warning("translation_artifact_retry", preview=translated[:80])
                translated = str(self._argos.translate(source, source_language, target_language))
        if has_translation_artifacts(translated):
            log.warning("translation_artifact_fallback")
            return source
        return translated.strip()

    def _installed_pair(self, source: str, target: str) -> bool:
        installed = self._packages.get_installed_packages()
        return any(pkg.from_code == source and pkg.to_code == target for pkg in installed)

    def _install_pair(self, source: str, target: str) -> bool:
        if self._installed_pair(source, target):
            return True
        if not self.allow_download:
            return False
        index = self._packages.get_available_packages()
        for pkg in index:
            if pkg.from_code == source and pkg.to_code == target:
                path = pkg.download()
                install_argosmodel(path)
                log.info("argos_package_installed", source=source, target=target)
                get_argos_engine().clear()
                return True
        return False

    def _ensure_package(self, source: str, target: str) -> None:
        if self._install_pair(source, target) or self._installed_pair(source, target):
            return
        if source != "en" and target != "en":
            left = self._install_pair(source, "en") or self._installed_pair(source, "en")
            right = self._install_pair("en", target) or self._installed_pair("en", target)
            if left and right:
                return
        if not self.allow_download:
            raise RuntimeError(
                "Argos language package is not installed. Enable "
                "'Allow Argos to download language packages' in settings "
                f"before downloading {source} -> {target}."
            )
        raise RuntimeError(f"argos package unavailable for {source} -> {target}")
