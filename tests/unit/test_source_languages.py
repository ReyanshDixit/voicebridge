from types import SimpleNamespace

from voicebridge.asr.factory import create_asr_engine, resolve_asr_backend
from voicebridge.asr.language_id import LanguageIdentifier
from voicebridge.asr.tinyasr_engine import ASREngine
from voicebridge.asr.whisper_engine import WhisperEngine
from voicebridge.core.pipeline import Pipeline
from voicebridge.languages import (
    looks_like_hinglish,
    pick_allowed_language,
)
from voicebridge.settings.schema import Settings


def test_constrained_source_languages_override_wins() -> None:
    settings = Settings(source_languages=["hi", "en"], source_language_override="es")
    assert settings.constrained_source_languages() == ("es",)
    auto = Settings(source_languages=["hi", "en"], source_language_override=None)
    assert auto.constrained_source_languages() == ("hi", "en")
    empty = Settings(source_languages=[], source_language_override=None)
    assert empty.constrained_source_languages() == ()


def test_pick_allowed_language_uses_probabilities() -> None:
    chosen = pick_allowed_language(
        "fr",
        ["en", "hi"],
        "en",
        [("fr", 0.7), ("hi", 0.2), ("en", 0.1)],
    )
    assert chosen == "hi"
    assert pick_allowed_language("de", [], "en") == "de"
    assert pick_allowed_language(None, [], "en") == "en"


def test_resolve_backend_uses_source_languages(monkeypatch) -> None:
    monkeypatch.setattr("voicebridge.asr.factory.whisper_available", lambda: True)
    assert resolve_asr_backend("auto", None, ["hi"]) == "whisper"
    monkeypatch.setattr("voicebridge.asr.factory.whisper_available", lambda: False)
    assert resolve_asr_backend("auto", None, ["hi"]) == "tinyasr"


def test_create_asr_engine_passes_allowed_languages(monkeypatch) -> None:
    monkeypatch.setattr("voicebridge.asr.factory.whisper_available", lambda: False)
    engine = create_asr_engine("tinyasr", language=None, source_languages=["en", "es"])
    assert isinstance(engine, ASREngine)
    assert engine.allowed_languages == ("en", "es")
    locked = create_asr_engine("tinyasr", language="en", source_languages=["es"])
    assert locked.language == "en"
    assert locked.allowed_languages == ()


def test_language_identifier_constrains_detection(monkeypatch) -> None:
    lid = LanguageIdentifier(fallback_language="en", allowed_languages=["en", "es"])
    lid._model = SimpleNamespace()
    lid._unavailable = False
    monkeypatch.setattr(lid, "_detect_with_model", lambda pcm, sr: "fr")
    lid._last_probs = [("fr", 0.8), ("es", 0.15), ("en", 0.05)]
    result = lid.detect(b"\x00\x10" * 80, 16000)
    assert result.language == "es"
    assert result.fallback is False


def test_language_identifier_empty_allowed_keeps_detection(monkeypatch) -> None:
    lid = LanguageIdentifier(fallback_language="en", allowed_languages=[])
    lid._model = SimpleNamespace()
    monkeypatch.setattr(lid, "_detect_with_model", lambda pcm, sr: "it")
    result = lid.detect(b"\x00\x10" * 80, 16000)
    assert result.language == "it"


def test_pipeline_override_beats_source_languages() -> None:
    class StubASR:
        last_language = "en"

        def transcribe(self, pcm, sample_rate):
            return "namaste"

    class StubLID:
        def detect(self, pcm, sample_rate):
            return "en"

    class StubTranslator:
        def translate(self, text, source, target):
            return f"{source}->{target}"

    pipeline = Pipeline(StubASR(), StubLID(), StubTranslator())
    pipeline.apply_source_languages(["en"], "hi")
    result = pipeline.run(
        pcm=b"\x00\x01",
        sample_rate=16000,
        target_language="en",
        source_language_override="hi",
        source_languages=["en"],
    )
    assert result.source_language == "hi"
    assert result.translated_text == "hi->en"


def test_pipeline_constrains_detected_language() -> None:
    class StubASR:
        def transcribe(self, pcm, sample_rate):
            return "bonjour"

    class StubLID:
        def detect(self, pcm, sample_rate):
            return "fr"

    class StubTranslator:
        def translate(self, text, source, target):
            return f"{source}:{text}"

    pipeline = Pipeline(StubASR(), StubLID(), StubTranslator())
    result = pipeline.run(
        pcm=b"\x00\x01",
        sample_rate=16000,
        target_language="de",
        source_languages=["en", "es"],
    )
    assert result.source_language in {"en", "es"}


def test_whisper_candidate_language_from_allowed() -> None:
    engine = WhisperEngine(language=None, allowed_languages=("en", "hi"))
    engine._model = type(
        "M",
        (),
        {
            "detect_language": staticmethod(
                lambda samples: ("fr", 0.7, [("fr", 0.7), ("hi", 0.2), ("en", 0.1)])
            )
        },
    )()
    engine.detect_language = lambda pcm, sample_rate: "hi"
    assert engine._candidate_language(b"\x00\x00" * 8, None) == "hi"
    locked = WhisperEngine(language="es", allowed_languages=("en", "hi"))
    assert locked._candidate_language(b"\x00\x00" * 8, None) == "es"


def test_pipeline_apply_source_languages_updates_engines() -> None:
    asr = ASREngine(language=None, allowed_languages=())
    lid = LanguageIdentifier(allowed_languages=())
    pipeline = Pipeline(asr, lid, None)
    pipeline.apply_source_languages(["en", "hi"], None)
    assert asr.allowed_languages == ("en", "hi")
    assert asr.language is None
    assert lid.allowed_languages == ("en", "hi")
    pipeline.apply_source_languages(["en", "hi"], "es")
    assert asr.language == "es"
    assert asr.allowed_languages == ()
    assert lid.allowed_languages == ()


def test_hinglish_marker_detection() -> None:
    assert looks_like_hinglish("mera naam reyansh hai") is True
    assert looks_like_hinglish("hello there friend") is False
    assert looks_like_hinglish("मेरा नाम है") is False
