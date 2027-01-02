import hashlib
from pathlib import Path
from types import SimpleNamespace

import pytest

from voicebridge.asr.language_id import LanguageIdentifier
from voicebridge.asr.tinyasr_engine import (
    ASREngine,
    ASRError,
    download_default_models,
    verify_tinyasr_cache,
)
from voicebridge.core.pipeline import Pipeline


class FakeStream:
    def __init__(self, language: str = "en") -> None:
        self.language = language

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return None

    def push(self, chunk):
        return [SimpleNamespace(code=self.language, words=[SimpleNamespace(text="hello")])]

    def finish(self):
        return []


class FakeModel:
    def __init__(self, ref, offline: bool = False) -> None:
        self.ref = ref
        self.offline = offline

    def stream(self, **kwargs):
        language = kwargs.get("language", "en")
        if isinstance(language, (list, tuple)):
            language = language[0]
        return FakeStream(str(language or "en"))


def test_language_id_model_load_and_detect(monkeypatch) -> None:
    monkeypatch.setattr(
        "voicebridge.asr.language_id._import_tinyasr",
        lambda: SimpleNamespace(Model=FakeModel),
    )
    lid = LanguageIdentifier(backend="tinyasr")
    result = lid.detect(b"\x00\x10" * 200, 16000)
    assert result.language == "en"
    assert result.fallback is False
    lid.warmup()


def test_language_id_detect_api_and_empty_audio(monkeypatch) -> None:
    class DetectModel:
        def detect(self, samples, sample_rate=16000, languages=None):
            return SimpleNamespace(language="es", probabilities={"es": 0.9, "en": 0.1})

    monkeypatch.setattr(
        "voicebridge.asr.language_id._import_tinyasr",
        lambda: SimpleNamespace(TinyLID=DetectModel),
    )
    lid = LanguageIdentifier()
    detected = lid.detect(b"\x00\x10" * 50, 16000)
    assert detected.language == "es"
    empty = lid.detect(b"", 16000)
    assert empty.fallback is True
    assert empty.reason == "empty_audio"


def test_language_id_wrong_sample_rate_falls_back(monkeypatch) -> None:
    monkeypatch.setattr(
        "voicebridge.asr.language_id._import_tinyasr",
        lambda: SimpleNamespace(Model=FakeModel),
    )
    lid = LanguageIdentifier(fallback_language="en")
    result = lid.detect(b"\x00\x10" * 20, 8000)
    assert result.fallback is True
    assert result.language == "en"


def test_language_id_whisper_unavailable(monkeypatch) -> None:
    def boom(*_args, **_kwargs):
        raise RuntimeError("no whisper")

    monkeypatch.setattr("voicebridge.asr.whisper_engine.WhisperEngine", boom)
    lid = LanguageIdentifier(backend="whisper", fallback_language="hi")
    result = lid.detect(b"\x00\x10" * 20, 16000)
    assert result.fallback is True
    assert result.language == "hi"


def test_language_id_whisper_detect_language() -> None:
    lid = LanguageIdentifier(backend="whisper", allowed_languages=["en", "hi"])
    fake = SimpleNamespace(
        last_language="fr",
        last_language_probs=[("fr", 0.6), ("hi", 0.3), ("en", 0.1)],
        allowed_languages=(),
        warmup=lambda: None,
        detect_language=lambda pcm, sr: "hi",
        transcribe=lambda pcm, sr: "x",
    )
    lid._whisper = fake
    result = lid.detect(b"\x00\x10" * 40, 16000)
    assert result.language == "hi"
    assert result.fallback is False


def test_tinyasr_real_model_load_and_transcribe() -> None:
    pytest.importorskip("tinyasr")
    import wave

    engine = ASREngine(language="en")
    engine.warmup()
    assert engine._api is not None
    with wave.open("tests/fixtures/north_wind_8s.wav", "rb") as handle:
        pcm = handle.readframes(handle.getnframes())
        sample_rate = handle.getframerate()
    text = engine.transcribe(pcm, sample_rate)
    assert text.strip()
    lid = LanguageIdentifier(backend="tinyasr")
    detected = lid.detect(pcm, sample_rate)
    assert detected.language in {"en", "es", "it", "pt"}


def test_tinyasr_offline_missing_cache(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(
        "voicebridge.asr.tinyasr_engine._import_tinyasr",
        lambda: SimpleNamespace(Model=FakeModel),
    )
    monkeypatch.setattr("voicebridge.config.models_dir", lambda: tmp_path)

    def missing_cache(model_ids=()):
        raise ASRError("tinyasr model en-es-it-pt is missing from cache")

    monkeypatch.setattr("voicebridge.asr.tinyasr_engine.verify_tinyasr_cache", missing_cache)
    engine = ASREngine(offline=True)
    with pytest.raises(ASRError):
        engine.warmup()


def test_tinyasr_corrupt_cache_logs_and_redownloads(monkeypatch, tmp_path: Path) -> None:
    (tmp_path / ".voicebridge-complete").write_text("deadbeef", encoding="utf-8")
    (tmp_path / "model.bin").write_bytes(b"abc")
    calls = {"download": 0}

    def fake_download(target: Path) -> None:
        calls["download"] += 1
        (target / ".voicebridge-complete").write_text("c2e03f26442ab2e4b9e14c3919a85eede2f86d84")

    monkeypatch.setattr("voicebridge.config.models_dir", lambda: tmp_path)
    monkeypatch.setattr("voicebridge.asr.tinyasr_engine.download_default_models", fake_download)
    monkeypatch.setattr(
        "voicebridge.asr.tinyasr_engine.verify_download_dir",
        lambda target: (_ for _ in ()).throw(ASRError("hash")),
    )
    monkeypatch.setattr(
        "voicebridge.asr.tinyasr_engine.verify_tinyasr_cache",
        lambda model_ids=(): None,
    )
    engine = ASREngine(offline=False)
    path = engine._ensure_models()
    assert calls["download"] == 1
    assert path == tmp_path


def test_tinyasr_download_failure_returns_none(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr("voicebridge.config.models_dir", lambda: tmp_path)
    monkeypatch.setattr(
        "voicebridge.asr.tinyasr_engine.download_default_models",
        lambda target: (_ for _ in ()).throw(ASRError("network down")),
    )
    engine = ASREngine()
    assert engine._ensure_models() is None


def test_tinyasr_model_load_failure_raises(monkeypatch) -> None:
    class Boom:
        def __init__(self, *args, **kwargs) -> None:
            raise RuntimeError("native boom")

    monkeypatch.setattr(
        "voicebridge.asr.tinyasr_engine._import_tinyasr",
        lambda: SimpleNamespace(Model=Boom),
    )
    monkeypatch.setattr(
        "voicebridge.asr.tinyasr_engine.verify_tinyasr_cache",
        lambda model_ids=(): None,
    )
    engine = ASREngine(model_path=Path("missing.bin"))
    with pytest.raises(ASRError, match="load failed"):
        engine.warmup()


def test_tinyasr_cache_hash_mismatch(monkeypatch, tmp_path: Path) -> None:
    digest = hashlib.sha256(b"good").hexdigest()
    assets = {
        "en-es-it-pt": {
            "sha256": digest,
            "size": 4,
            "url": "https://example/c2e03f26442ab2e4b9e14c3919a85eede2f86d84/model.gz",
        },
        "silero_vad": {
            "sha256": digest,
            "size": 4,
            "url": "https://example/c2e03f26442ab2e4b9e14c3919a85eede2f86d84/vad.gz",
        },
    }
    cache = tmp_path / "cache"
    cache.mkdir()
    (cache / f"{digest}.gz").write_bytes(b"bad!")
    monkeypatch.setattr("voicebridge.asr.tinyasr_engine._tinyasr_assets", lambda: assets)
    import platformdirs

    monkeypatch.setattr(platformdirs, "user_cache_path", lambda *_args, **_kwargs: cache)
    with pytest.raises(ASRError, match="hash"):
        verify_tinyasr_cache()


def test_download_default_models_requires_revision(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(
        "voicebridge.asr.tinyasr_engine._import_tinyasr",
        lambda: (_ for _ in ()).throw(ASRError("missing")),
    )
    monkeypatch.setenv("VOICEBRIDGE_ASR_HF_REPO", "example/asr")
    monkeypatch.delenv("VOICEBRIDGE_ASR_HF_REVISION", raising=False)
    with pytest.raises(ASRError, match="REVISION"):
        download_default_models(tmp_path)


def test_pipeline_survives_asr_and_lid_failures() -> None:
    class BoomASR:
        def transcribe(self, pcm, sample_rate):
            raise RuntimeError("asr down")

    class BoomLID:
        def detect(self, pcm, sample_rate):
            raise RuntimeError("lid down")

    pipeline = Pipeline(BoomASR(), BoomLID(), None)
    result = pipeline.run(pcm=b"\x00\x01", sample_rate=16000, target_language="en")
    assert result.source_text == ""
    assert result.translated_text == ""
    pipeline.warmup()


def test_tinyasr_allowed_language_stream(monkeypatch, tmp_path: Path) -> None:
    engine = ASREngine(model_path=tmp_path / "model.bin", allowed_languages=("en", "es", "hi"))
    (tmp_path / "model.bin").write_bytes(b"abc")
    engine._api = FakeModel("en")
    assert engine._stream_language() == ("en", "es")
    pcm = b"\x00\x10" * 800
    assert "hello" in engine.transcribe(pcm, 16000)


def test_import_tinyasr_missing(monkeypatch) -> None:
    import voicebridge.asr.tinyasr_engine as tiny

    def boom(name: str):
        raise ImportError("no tinyasr")

    monkeypatch.setattr(tiny.importlib, "import_module", boom)
    with pytest.raises(ASRError, match="not installed"):
        tiny._import_tinyasr()


def test_tinyasr_assets_and_cache_errors(monkeypatch, tmp_path: Path) -> None:
    import voicebridge.asr.tinyasr_engine as tiny

    monkeypatch.setattr(
        tiny.importlib,
        "import_module",
        lambda name: (
            (_ for _ in ()).throw(RuntimeError("no assets"))
            if name in {"tinyasr._models", "importlib.resources"}
            else __import__(name)
        ),
    )
    with pytest.raises(ASRError, match="pins"):
        tiny._tinyasr_assets()

    monkeypatch.setattr(tiny, "_tinyasr_assets", lambda: {})
    with pytest.raises(ASRError, match="pin missing"):
        verify_tinyasr_cache(("en-es-it-pt",))

    monkeypatch.setattr(
        tiny,
        "_tinyasr_assets",
        lambda: {
            "en-es-it-pt": {"sha256": "abc", "size": 1, "url": "https://example/unpinned"},
        },
    )
    with pytest.raises(ASRError, match="pinned"):
        verify_tinyasr_cache(("en-es-it-pt",))

    digest = "abcd"
    monkeypatch.setattr(
        tiny,
        "_tinyasr_assets",
        lambda: {
            "en-es-it-pt": {
                "sha256": digest,
                "size": 1,
                "url": f"https://example/{tiny.PINNED_TINYASR_REVISION}/m.gz",
            }
        },
    )
    import platformdirs

    monkeypatch.setattr(platformdirs, "user_cache_path", lambda *_a, **_k: tmp_path)
    with pytest.raises(ASRError, match="missing from cache"):
        verify_tinyasr_cache(("en-es-it-pt",))


def test_verify_download_dir_errors(tmp_path: Path, monkeypatch) -> None:
    from voicebridge.asr.tinyasr_engine import verify_download_dir

    with pytest.raises(ASRError, match="missing"):
        verify_download_dir(tmp_path / "nope")
    payload = tmp_path / "model.bin"
    payload.write_bytes(b"abc")
    monkeypatch.setenv("VOICEBRIDGE_ASR_SHA256", "00" * 32)
    with pytest.raises(ASRError, match="hash"):
        verify_download_dir(tmp_path)
    monkeypatch.delenv("VOICEBRIDGE_ASR_SHA256")
    (tmp_path / ".voicebridge-complete").write_text("other", encoding="utf-8")
    with pytest.raises(ASRError, match="marker"):
        verify_download_dir(tmp_path)


def test_tinyasr_legacy_api_and_live_partials(tmp_path: Path) -> None:
    class Legacy:
        def transcribe(self, samples, language=None):
            return SimpleNamespace(text="legacy")

    engine = ASREngine(language="en")
    engine._api = Legacy()
    pcm = b"\x00\x10" * 40
    assert engine.transcribe(pcm, 16000) == "legacy"
    with pytest.raises(ASRError, match="16000"):
        engine.transcribe(pcm, 8000)
    engine.push_live(b"\x00\x10")
    assert engine.finish_live() == ""

    class PartialStream(FakeStream):
        def push(self, chunk):
            word = SimpleNamespace(text="hel")
            return [SimpleNamespace(code="en", open=[word], tail=[], words=None)]

        def finish(self):
            return [SimpleNamespace(code="en", words=[SimpleNamespace(text="hello")])]

        def __exit__(self, *args):
            raise RuntimeError("close failed")

        def close(self):
            return None

    class PartialModel:
        def stream(self, **kwargs):
            return PartialStream()

    live = ASREngine(language="en")
    live._api = PartialModel()
    live.begin_live("en")
    assert "hel" in live.push_live(b"\x00\x10" * 10 + b"\x00")
    assert live.finish_live()
    live.close_live()
    assert live.supports_streaming() is True


def test_tinyasr_ensure_legacy_and_typeerror(monkeypatch, tmp_path: Path) -> None:
    class OldModel:
        def __init__(self, ref) -> None:
            self.ref = ref

        def stream(self, **kwargs):
            return FakeStream()

    monkeypatch.setattr(
        "voicebridge.asr.tinyasr_engine._import_tinyasr",
        lambda: SimpleNamespace(Model=OldModel),
    )
    monkeypatch.setattr(
        "voicebridge.asr.tinyasr_engine.verify_tinyasr_cache",
        lambda model_ids=(): None,
    )
    engine = ASREngine()
    engine.model_path = tmp_path
    engine.warmup()
    assert isinstance(engine._api, OldModel)

    class LegacyAPI:
        def __init__(self, model_path=None) -> None:
            self.model_path = model_path

    monkeypatch.setattr(
        "voicebridge.asr.tinyasr_engine._import_tinyasr",
        lambda: SimpleNamespace(TinyASR=LegacyAPI),
    )
    legacy = ASREngine(model_path=tmp_path)
    legacy.warmup()
    assert isinstance(legacy._api, LegacyAPI)

    broken = ASREngine()
    monkeypatch.setattr(
        "voicebridge.asr.tinyasr_engine._import_tinyasr",
        lambda: (_ for _ in ()).throw(ASRError("missing")),
    )
    assert broken.supports_streaming() is False


def test_download_models_helper_and_hf(monkeypatch, tmp_path: Path) -> None:
    class Helper:
        def download_models(self, target: str) -> None:
            Path(target, "model.bin").write_bytes(b"abc")

    monkeypatch.setattr(
        "voicebridge.asr.tinyasr_engine._import_tinyasr",
        lambda: Helper(),
    )
    download_default_models(tmp_path / "helper")
    assert (tmp_path / "helper" / ".voicebridge-complete").exists()

    monkeypatch.setattr(
        "voicebridge.asr.tinyasr_engine._import_tinyasr",
        lambda: (_ for _ in ()).throw(ASRError("missing")),
    )
    monkeypatch.delenv("VOICEBRIDGE_ASR_HF_REPO", raising=False)
    with pytest.raises(ASRError, match="VOICEBRIDGE_ASR_HF_REPO"):
        download_default_models(tmp_path / "none")

    class Hub:
        def snapshot_download(self, repo_id, revision, local_dir):
            Path(local_dir, "weights.bin").write_bytes(b"xyz")

    monkeypatch.setenv("VOICEBRIDGE_ASR_HF_REPO", "example/asr")
    monkeypatch.setenv("VOICEBRIDGE_ASR_HF_REVISION", "abc123")
    monkeypatch.setattr(
        "voicebridge.asr.tinyasr_engine.importlib.import_module",
        lambda name: Hub() if name == "huggingface_hub" else __import__(name),
    )
    download_default_models(tmp_path / "hf")
    assert (tmp_path / "hf" / ".voicebridge-complete").read_text(encoding="utf-8") == "abc123"


def test_offline_env_and_corrupt_offline_cache(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("VOICEBRIDGE_ASR_OFFLINE", "1")
    engine = ASREngine()
    assert engine.offline is True
    (tmp_path / ".voicebridge-complete").write_text("bad", encoding="utf-8")
    monkeypatch.setattr("voicebridge.config.models_dir", lambda: tmp_path)
    monkeypatch.setattr(
        "voicebridge.asr.tinyasr_engine.verify_download_dir",
        lambda target: (_ for _ in ()).throw(ASRError("corrupt")),
    )
    assert engine._ensure_models() is None
    empty = ASREngine(offline=True)
    monkeypatch.setattr("voicebridge.config.models_dir", lambda: tmp_path / "missing")
    (tmp_path / "missing").mkdir()
    assert empty._ensure_models() is None


def test_language_id_helpers_and_no_api(monkeypatch) -> None:
    lid = LanguageIdentifier(allowed_languages=["en"])
    fake = SimpleNamespace(allowed_languages=())
    lid._whisper = fake
    lid.set_allowed_languages(["hi", "en"])
    assert fake.allowed_languages == ("hi", "en")
    monkeypatch.setattr(
        "voicebridge.asr.language_id._import_tinyasr",
        lambda: SimpleNamespace(),
    )
    empty = LanguageIdentifier()
    result = empty.detect(b"\x00\x10" * 8, 16000)
    assert result.fallback is True
    lid.warmup()


def test_install_argosmodel_avoids_translate_import(tmp_path: Path, monkeypatch) -> None:
    pytest.importorskip("argostranslate")
    import sys
    import zipfile

    from argostranslate import settings

    from voicebridge.translation.argos_runtime import install_argosmodel

    archive = tmp_path / "toy.argosmodel"
    with zipfile.ZipFile(archive, "w") as handle:
        handle.writestr("toy_pair/metadata.json", "{}")
    monkeypatch.setattr(settings, "package_data_dir", tmp_path / "packages")
    sys.modules.pop("argostranslate.translate", None)
    sys.modules.pop("torch", None)
    install_argosmodel(archive)
    assert (tmp_path / "packages" / "toy_pair" / "metadata.json").is_file()
    assert "argostranslate.translate" not in sys.modules
    assert "torch" not in sys.modules
    with pytest.raises(RuntimeError, match="invalid"):
        install_argosmodel(tmp_path / "missing.argosmodel")


def test_real_argos_runtime_translates() -> None:
    pytest.importorskip("argostranslate")
    pytest.importorskip("ctranslate2")
    import argostranslate.package as packages

    from voicebridge.translation.argos_provider import ArgosProvider
    from voicebridge.translation.argos_runtime import get_argos_engine

    installed = {(pkg.from_code, pkg.to_code) for pkg in packages.get_installed_packages()}
    if ("en", "hi") not in installed or ("hi", "en") not in installed:
        ArgosProvider(allow_download=True).translate("hello", "en", "hi")
    engine = get_argos_engine()
    translated = engine.translate("hello", "en", "hi")
    assert translated.strip()
    assert translated.strip() != "hello"
    back = engine.translate("नमस्ते", "hi", "en")
    assert back.strip()
    pivoted = engine.translate("hello", "en", "en")
    assert pivoted == "hello"
