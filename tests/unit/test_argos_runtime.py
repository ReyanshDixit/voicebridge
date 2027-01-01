import os
import threading

from voicebridge.translation.argos_provider import (
    SAFE_CHUNK_TYPE,
    ArgosProvider,
    configure_argos_runtime,
)
from voicebridge.translation.quality import has_translation_artifacts, sanitize_translation


def test_configure_argos_runtime_forces_minisbd(monkeypatch) -> None:
    monkeypatch.delenv("ARGOS_CHUNK_TYPE", raising=False)
    configure_argos_runtime()
    assert os.environ["ARGOS_CHUNK_TYPE"] == SAFE_CHUNK_TYPE
    assert SAFE_CHUNK_TYPE == "MINISBD"


def test_argos_ensure_sets_minisbd_before_import(monkeypatch) -> None:
    called = {"configured": False}

    def fake_configure() -> None:
        called["configured"] = True
        os.environ["ARGOS_CHUNK_TYPE"] = "MINISBD"

    monkeypatch.setattr(
        "voicebridge.translation.argos_provider.configure_argos_runtime",
        fake_configure,
    )
    provider = ArgosProvider()
    try:
        provider._ensure()
    except RuntimeError as exc:
        if "not installed" not in str(exc):
            raise
    assert called["configured"] is True
    assert os.environ.get("ARGOS_CHUNK_TYPE") == "MINISBD"


def test_artifact_detection_and_fallback() -> None:
    garbled = "<blank>sदानों के बीच में एकलंबन उलट गया था।"
    assert has_translation_artifacts(garbled) is True
    assert sanitize_translation("hello", garbled) == "hello"
    assert sanitize_translation("hello", "नमस्ते") == "नमस्ते"


def test_argos_retries_then_falls_back_on_artifacts() -> None:
    calls = {"count": 0}

    class FakeArgos:
        def translate(self, text, source, target):
            calls["count"] += 1
            if calls["count"] == 1:
                return "<blank>sदानों के बीच"
            return "<unk> फिर से"

    provider = ArgosProvider()
    provider._loaded = True
    provider._argos = FakeArgos()
    installed = type("Pkg", (), {"from_code": "en", "to_code": "hi"})()
    provider._packages = type(
        "P",
        (),
        {"get_installed_packages": staticmethod(lambda: [installed])},
    )()
    assert provider.translate("hello there", "en", "hi") == "hello there"
    assert calls["count"] == 2


def test_argos_translate_is_serialized() -> None:
    active = {"count": 0, "max": 0}
    lock = threading.Lock()

    class FakeArgos:
        def translate(self, text, source, target):
            with lock:
                active["count"] += 1
                active["max"] = max(active["max"], active["count"])
            try:
                return "नमस्ते"
            finally:
                with lock:
                    active["count"] -= 1

    provider = ArgosProvider()
    provider._loaded = True
    provider._argos = FakeArgos()
    installed = type("Pkg", (), {"from_code": "en", "to_code": "hi"})()
    provider._packages = type(
        "P",
        (),
        {"get_installed_packages": staticmethod(lambda: [installed])},
    )()

    threads = [
        threading.Thread(target=lambda: provider.translate("hello", "en", "hi")) for _ in range(4)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert active["max"] == 1
