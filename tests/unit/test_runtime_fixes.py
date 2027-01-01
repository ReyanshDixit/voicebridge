import json
import sys
import types
from pathlib import Path

import pytest
from pydantic import ValidationError
from typer.testing import CliRunner

from voicebridge.asr.tinyasr_engine import ASRError, _import_tinyasr, download_default_models
from voicebridge.cli import app
from voicebridge.core.pipeline import Pipeline
from voicebridge.hotkeys import manager
from voicebridge.hotkeys.manager import HotkeyError, HotkeyManager
from voicebridge.platform.permissions import ensure_accessibility, ensure_all
from voicebridge.settings.schema import Settings
from voicebridge.settings.store import SettingsStore
from voicebridge.translation import create_provider
from voicebridge.translation.argos_provider import ArgosProvider


class _Events:
    def __init__(self) -> None:
        self.events: list[tuple[str, dict[str, object]]] = []

    def info(self, event: str, **kwargs: object) -> None:
        self.events.append((event, kwargs))

    def warning(self, event: str, **kwargs: object) -> None:
        self.events.append((event, kwargs))

    def error(self, event: str, **kwargs: object) -> None:
        self.events.append((event, kwargs))


def test_default_hotkey_and_known_key_grammar() -> None:
    assert Settings().hotkey == "<ctrl>+<alt>+<space>"
    assert Settings(hotkey="<CTRL>+<ALT>+<SPACE>").hotkey == "<CTRL>+<ALT>+<SPACE>"
    with pytest.raises(ValidationError, match="known <key> name"):
        Settings(hotkey="<ctrl>+<notakey>")
    with pytest.raises(ValidationError, match="duplicate token"):
        Settings(hotkey="<ctrl>+<ctrl>")


def test_hotkey_error_includes_offending_token(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(mapping: object) -> object:
        raise ValueError("<notakey>")

    monkeypatch.setattr(manager.keyboard, "GlobalHotKeys", boom, raising=False)
    with pytest.raises(HotkeyError, match="offending token '<notakey>'"):
        HotkeyManager("<ctrl>+<notakey>", lambda: None).start()


def test_hotkey_reload_rebuilds_listener(monkeypatch: pytest.MonkeyPatch) -> None:
    created: list[object] = []

    class FakeListener:
        def __init__(self, mapping: dict[str, object]) -> None:
            self.mapping = mapping
            self.started = False
            self.stopped = False
            created.append(self)

        def start(self) -> None:
            self.started = True

        def stop(self) -> None:
            self.stopped = True

    monkeypatch.setattr(manager.keyboard, "GlobalHotKeys", FakeListener, raising=False)
    hotkeys = HotkeyManager("<ctrl>+<alt>+<space>", lambda: None)
    hotkeys.start()
    hotkeys.reload("<ctrl>+<shift>+<space>")
    first = created[0]
    second = created[1]
    assert isinstance(first, FakeListener)
    assert isinstance(second, FakeListener)
    assert first.stopped is True
    assert second.started is True
    assert hotkeys.hotkey == "<ctrl>+<shift>+<space>"
    assert "<ctrl>+<shift>+<space>" in second.mapping


def test_load_migrates_empty_and_bare_space(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    events = _Events()
    monkeypatch.setattr("voicebridge.settings.store.log", events)
    path = tmp_path / "settings.json"
    path.write_text(
        json.dumps({"hotkey": "<ctrl>+space", "target_language": "fr"}),
        encoding="utf-8",
    )
    loaded = SettingsStore(path).load()
    assert loaded.hotkey == "<ctrl>+<alt>+<space>"
    assert loaded.target_language == "fr"
    assert events.events[0][0] == "hotkey_migrated"

    path.write_text(json.dumps({"hotkey": ""}), encoding="utf-8")
    assert SettingsStore(path).load().hotkey == "<ctrl>+<alt>+<space>"
    path.write_text(json.dumps({"hotkey": "<ctrl>+<space>"}), encoding="utf-8")
    assert SettingsStore(path).load().hotkey == "<ctrl>+<space>"


def test_tinyasr_missing_and_manual_model_hint(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    sys.modules.pop("tinyasr", None)
    with pytest.raises(ASRError, match=r"tinyasr not installed\. Run: pip install tinyasr"):
        _import_tinyasr()
    mod = types.ModuleType("tinyasr")
    monkeypatch.setitem(sys.modules, "tinyasr", mod)
    monkeypatch.delenv("VOICEBRIDGE_ASR_HF_REPO", raising=False)
    monkeypatch.setattr("voicebridge.config.models_dir", lambda: tmp_path)
    events = _Events()
    monkeypatch.setattr("voicebridge.asr.tinyasr_engine.log", events)
    download_default_models(tmp_path)
    warning = events.events[0]
    assert warning[0] == "tinyasr_download_models_missing"
    hint = str(warning[1]["hint"])
    assert "https://huggingface.co/TelegramMessenger/TinyASR" in hint
    assert str(tmp_path) in hint


def test_argos_missing_is_optional(monkeypatch: pytest.MonkeyPatch) -> None:
    real_import = __import__

    def fake_import(name: str, *args: object, **kwargs: object) -> object:
        if name.startswith("argostranslate"):
            raise ImportError(name)
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr("builtins.__import__", fake_import)
    with pytest.raises(RuntimeError, match="pip install argostranslate"):
        ArgosProvider().translate("hi", "en", "es")
    assert create_provider("argos", Settings()) is None


class _BoomTranslator:
    def translate(self, text: str, source: str, target: str) -> str:
        raise RuntimeError("argostranslate not installed. Run: pip install argostranslate")


class _StubASR:
    def transcribe(self, pcm: bytes, sample_rate: int) -> str:
        return "namaste"


class _StubLID:
    def detect(self, pcm: bytes, sample_rate: int) -> str:
        return "hi"


def test_pipeline_skips_unavailable_translation() -> None:
    result = Pipeline(
        asr=_StubASR(),
        lid=_StubLID(),
        translator=_BoomTranslator(),
    ).run(pcm=b"", sample_rate=16000, target_language="en")
    assert result.translation_applied is False
    assert result.translated_text == "namaste"
    assert result.source_text == "namaste"


def test_ensure_all_windows_and_macos(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "win32")
    assert ensure_all() == {
        "microphone": True,
        "accessibility": True,
        "input_monitoring": True,
    }

    quartz = types.ModuleType("Quartz")
    quartz.CGPreflightListenEventAccess = lambda: True
    services = types.ModuleType("ApplicationServices")
    services.AXIsProcessTrusted = lambda: True
    monkeypatch.setitem(sys.modules, "Quartz", quartz)
    monkeypatch.setitem(sys.modules, "ApplicationServices", services)
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr("voicebridge.platform.permissions.ensure_microphone", lambda: True)
    status = ensure_all()
    assert status == {
        "microphone": True,
        "accessibility": True,
        "input_monitoring": True,
    }
    assert ensure_accessibility() is True

    real_import = __import__

    def hide_quartz(name: str, *args: object, **kwargs: object) -> object:
        if name == "Quartz":
            raise ImportError(name)
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr("builtins.__import__", hide_quartz)
    sys.modules.pop("Quartz", None)
    assert ensure_all()["input_monitoring"] is False


def test_doctor_command(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    from io import StringIO

    from rich.console import Console

    monkeypatch.setattr(
        "voicebridge.platform.permissions.ensure_all",
        lambda: {"microphone": True, "accessibility": False, "input_monitoring": True},
    )
    monkeypatch.setattr("voicebridge.cli.config_dir", lambda: tmp_path)
    monkeypatch.setattr("voicebridge.cli.models_dir", lambda: tmp_path / "models")
    buffer = StringIO()
    monkeypatch.setattr(
        "voicebridge.cli.console",
        Console(file=buffer, force_terminal=False, width=200),
    )
    result = CliRunner().invoke(app, ["doctor"])
    assert result.exit_code == 0
    output = buffer.getvalue()
    assert "microphone" in output
    assert "accessibility" in output
    assert "input_monitoring" in output
    assert str(tmp_path / "settings.json") in output
    assert str(tmp_path / "models") in output
    assert "tinyasr" in output
    assert "argostranslate" in output
    assert "not importable" in output
