from typing import Any

from voicebridge.logging_setup import get_logger
from voicebridge.translation.base import TranslationProvider

log = get_logger(__name__)


class ArgosProvider(TranslationProvider):
    def __init__(self, allow_download: bool = False) -> None:
        self.allow_download = allow_download
        self._loaded = False
        self._argos: Any = None
        self._packages: Any = None

    def _ensure(self) -> None:
        if self._loaded:
            return
        try:
            import argostranslate.package as ap
            import argostranslate.translate as at

            self._argos = at
            self._packages = ap
            self._loaded = True
        except ImportError as exc:
            raise RuntimeError("argostranslate not installed") from exc

    def translate(self, text: str, source_language: str, target_language: str) -> str:
        self._ensure()
        self._ensure_package(source_language, target_language)
        return self._argos.translate(text, source_language, target_language)

    def _ensure_package(self, source: str, target: str) -> None:
        installed = self._packages.get_installed_packages()
        for pkg in installed:
            if pkg.from_code == source and pkg.to_code == target:
                return
        if not self.allow_download:
            raise RuntimeError(
                "Argos language package is not installed. Enable "
                "'Allow Argos to download language packages' in settings "
                f"before downloading {source} -> {target}."
            )
        index = self._packages.get_available_packages()
        for pkg in index:
            if pkg.from_code == source and pkg.to_code == target:
                path = pkg.download()
                self._packages.install_from_path(path)
                log.info("argos_package_installed", source=source, target=target)
                return
        raise RuntimeError(f"argos package unavailable for {source} -> {target}")
