import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from typer.testing import CliRunner

from voicebridge.asr.factory import create_asr_engine
from voicebridge.asr.language_id import LanguageIdentifier
from voicebridge.asr.tinyasr_engine import ASREngine, ASRError
from voicebridge.asr.whisper_engine import WhisperEngine, WhisperError, whisper_available
from voicebridge.cli import app
from voicebridge.platform.permissions import (
    ensure_accessibility,
    ensure_input_monitoring,
    ensure_microphone,
    macos_permission_report,
)
from voicebridge.translation.api_provider import APIProvider
from voicebridge.translation.nllb_provider import NLLBProvider
from voicebridge.ui.fonts import apply_script_font, candidate_fonts
from voicebridge.ui.theme import palette


def test_cli_status_and_version() -> None:
    runner = CliRunner()
    status = runner.invoke(app, ["status"])
    version = runner.invoke(app, ["version"])
    assert status.exit_code == 0
    assert "target_language=" in status.stdout
    assert version.exit_code == 0
    assert version.stdout.strip()


def test_cli_download_models_handles_missing_asr(monkeypatch) -> None:
    monkeypatch.setattr(
        "voicebridge.asr.tinyasr_engine.download_default_models",
        lambda target: (_ for _ in ()).throw(ASRError("missing")),
    )
    monkeypatch.setattr("voicebridge.asr.whisper_engine.whisper_available", lambda: False)
    runner = CliRunner()
    result = runner.invoke(app, ["download-models"])
    assert result.exit_code == 0
    assert "Done." in result.stdout


def test_cli_main_defaults_to_run(monkeypatch) -> None:
    called = {"run": False}

    def fake_run() -> None:
        called["run"] = True

    monkeypatch.setattr("voicebridge.app.run_app", fake_run)
    monkeypatch.setattr(sys, "argv", ["voicebridge"])
    from voicebridge.cli import main

    try:
        main()
    except SystemExit as exc:
        assert exc.code == 0
    assert called["run"] is True


def test_permissions_helpers(monkeypatch) -> None:
    monkeypatch.setattr(
        "voicebridge.platform.permissions.ensure_microphone",
        lambda: True,
    )
    assert ensure_microphone() in {True, False}
    report = macos_permission_report()
    assert len(report) == 3
    monkeypatch.setattr(sys, "platform", "linux")
    assert ensure_accessibility() is True
    assert ensure_input_monitoring() is True


def test_nllb_language_map_and_missing_transformers() -> None:
    provider = NLLBProvider()
    assert provider._map_language("hi") == "hin_Deva"
    assert provider._map_language("xx") == "xx"
    with pytest.raises(RuntimeError, match="transformers"):
        provider.translate("hello", "en", "hi")


def test_api_provider_success_and_retry() -> None:
    import httpx

    calls = {"count": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        if calls["count"] == 1:
            return httpx.Response(500, json={"error": "nope"})
        return httpx.Response(200, json={"translatedText": "hello"})

    provider = APIProvider(
        "https://example.com/translate",
        api_key="secret",
        transport=httpx.MockTransport(handler),
        sleep=lambda _s: None,
    )
    assert provider.translate("hola", "es", "en") == "hello"
    assert calls["count"] == 2


def test_theme_and_fonts() -> None:
    assert palette("dark")["bg"]
    assert palette("light")["fg"]
    assert candidate_fonts("hi")
    widget = MagicMock()
    widget.tk.call.return_value = ["Noto Sans Devanagari", "FreeSans"]
    family = apply_script_font(widget, "hi")
    assert family


def test_create_asr_engine_tiny(monkeypatch) -> None:
    monkeypatch.setattr("voicebridge.asr.factory.whisper_available", lambda: False)
    engine = create_asr_engine("auto", language="en")
    assert isinstance(engine, ASREngine)


def test_whisper_engine_with_fake_model(monkeypatch, tmp_path: Path) -> None:
    engine = WhisperEngine(model_path=tmp_path, language="hi")

    class FakeModel:
        def transcribe(self, samples, **kwargs):
            segment = SimpleNamespace(text="नमस्ते")
            info = SimpleNamespace(language="hi")
            return [segment], info

    engine._model = FakeModel()
    pcm = b"\x00\x10" * 16000
    assert engine.transcribe(pcm, 16000) == "नमस्ते"
    engine.begin_live("hi")
    engine.push_live(pcm)
    assert engine.finish_live() == "नमस्ते"
    engine.close_live()
    with pytest.raises(WhisperError):
        engine.transcribe(b"", 16000)
    with pytest.raises(WhisperError):
        engine.transcribe(pcm, 8000)


def test_tinyasr_engine_with_fake_api() -> None:
    engine = ASREngine(language="en")
    engine._api = SimpleNamespace(
        transcribe=lambda samples, language=None: SimpleNamespace(text="hello")
    )
    pcm = b"\x00\x10" * 160
    assert engine.transcribe(pcm, 16000) == "hello"
    with pytest.raises(ASRError):
        engine.transcribe(b"", 16000)


def test_language_id_whisper_backend(monkeypatch) -> None:
    lid = LanguageIdentifier(backend="whisper")
    fake = SimpleNamespace(last_language="hi", warmup=lambda: None, transcribe=lambda pcm, sr: "x")
    lid._whisper = fake
    result = lid.detect(b"\x00\x10" * 100, 16000)
    assert result.language == "hi"
    assert result.fallback is False


def test_whisper_available_flag() -> None:
    assert whisper_available() in {True, False}


def test_tray_icon_fallback_and_menu(monkeypatch) -> None:
    from voicebridge.ui.tray import TrayIcon

    tray = TrayIcon(lambda: None, lambda: None, lambda: None)
    image = tray._image()
    assert image.size[0] == 64
    menu = tray._menu()
    assert menu is not None
    tray.notify("t", "m")
    tray.stop()
