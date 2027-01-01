import re
import sys
import threading
import types
import zipfile
from pathlib import Path
from typing import Any

from voicebridge.logging_setup import get_logger

log = get_logger(__name__)

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?।])\s+")
_ENGINE_LOCK = threading.Lock()
_ENGINE: "ArgosCTranslateEngine | None" = None


def install_stanza_stub() -> None:
    if "stanza" in sys.modules:
        return
    stub = types.ModuleType("stanza")

    def _unavailable(*_args: Any, **_kwargs: Any) -> Any:
        raise RuntimeError("stanza is disabled; VoiceBridge translates with MiniSBD or CTranslate2")

    stub.Pipeline = _unavailable  # type: ignore[attr-defined]
    sys.modules["stanza"] = stub


def install_argosmodel(path: str | Path) -> None:
    archive = Path(path)
    if not zipfile.is_zipfile(archive):
        raise RuntimeError(f"invalid Argos model archive: {archive}")
    from argostranslate import settings

    settings.package_data_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as zipf:
        zipf.extractall(path=settings.package_data_dir)


def split_sentences(text: str) -> list[str]:
    cleaned = (text or "").strip()
    if not cleaned:
        return []
    parts = [part.strip() for part in _SENTENCE_SPLIT.split(cleaned) if part.strip()]
    return parts or [cleaned]


class ArgosCTranslateEngine:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._packages: dict[tuple[str, str], Any] = {}
        self._translators: dict[tuple[str, str], Any] = {}

    def translate(self, text: str, source_language: str, target_language: str) -> str:
        source = (source_language or "").strip().lower()
        target = (target_language or "").strip().lower()
        if not text.strip():
            return ""
        if source == target:
            return text
        direct = self._translate_pair(text, source, target)
        if direct is not None:
            return direct
        if source != "en" and target != "en":
            pivoted = self._translate_pair(text, source, "en")
            if pivoted:
                relayed = self._translate_pair(pivoted, "en", target)
                if relayed is not None:
                    return relayed
        raise RuntimeError(f"argos package unavailable for {source} -> {target}")

    def _translate_pair(self, text: str, source: str, target: str) -> str | None:
        package = self._package(source, target)
        if package is None:
            return None
        translator = self._translator(source, target, package)
        sentences = split_sentences(text)
        pieces: list[str] = []
        for sentence in sentences:
            tokens = package.tokenizer.encode(sentence)
            prefix = getattr(package, "target_prefix", "") or ""
            kwargs: dict[str, Any] = {
                "beam_size": 4,
                "num_hypotheses": 1,
                "replace_unknowns": True,
                "length_penalty": 0.2,
            }
            if prefix:
                kwargs["target_prefix"] = [[prefix]]
            results = translator.translate_batch([tokens], **kwargs)
            decoded = package.tokenizer.decode(results[0].hypotheses[0]).strip()
            if prefix and decoded.startswith(prefix):
                decoded = decoded[len(prefix) :].strip()
            pieces.append(decoded)
        return " ".join(part for part in pieces if part).strip()

    def _package(self, source: str, target: str) -> Any | None:
        key = (source, target)
        with self._lock:
            cached = self._packages.get(key)
            if cached is not None:
                return cached
        import argostranslate.package as packages

        for package in packages.get_installed_packages():
            if package.from_code == source and package.to_code == target:
                with self._lock:
                    self._packages[key] = package
                return package
        return None

    def _translator(self, source: str, target: str, package: Any) -> Any:
        key = (source, target)
        with self._lock:
            cached = self._translators.get(key)
            if cached is not None:
                return cached
        import ctranslate2

        model_path = Path(package.package_path) / "model"
        translator = ctranslate2.Translator(str(model_path), device="cpu")
        with self._lock:
            existing = self._translators.get(key)
            if existing is not None:
                return existing
            self._translators[key] = translator
            log.info("argos_translator_cached", source=source, target=target)
            return translator

    def clear(self) -> None:
        with self._lock:
            self._packages.clear()
            self._translators.clear()


def get_argos_engine() -> ArgosCTranslateEngine:
    global _ENGINE
    with _ENGINE_LOCK:
        if _ENGINE is None:
            _ENGINE = ArgosCTranslateEngine()
        return _ENGINE
