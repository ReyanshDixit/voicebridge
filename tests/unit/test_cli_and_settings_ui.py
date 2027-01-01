from typer.testing import CliRunner

from voicebridge.cli import app
from voicebridge.settings.schema import Settings
from voicebridge.ui.settings_window import show_settings, show_tk_settings


class FakeVar:
    def __init__(self, value=None) -> None:
        self._value = value

    def get(self):
        return self._value

    def set(self, value) -> None:
        self._value = value


class FakeWidget:
    def __init__(self, *args, **kwargs) -> None:
        self.kwargs = kwargs
        self._value = kwargs.get("textvariable")

    def pack(self, **_kwargs) -> None:
        return None

    def set(self, value) -> None:
        self._value = value

    def get(self):
        if isinstance(self._value, FakeVar):
            return self._value.get()
        if self._value is None:
            return "en  English"
        return self._value


class FakeRoot:
    def title(self, _value) -> None:
        return None

    def geometry(self, _value) -> None:
        return None

    def attributes(self, *_args) -> None:
        return None

    def configure(self, **_kwargs) -> None:
        return None

    def mainloop(self) -> None:
        return None

    def destroy(self) -> None:
        return None


def _patch_tk(monkeypatch) -> None:
    monkeypatch.setattr("voicebridge.ui.settings_window.tk.Tk", lambda: FakeRoot())
    monkeypatch.setattr("voicebridge.ui.settings_window.tk.Frame", FakeWidget)
    monkeypatch.setattr("voicebridge.ui.settings_window.tk.Label", FakeWidget)
    monkeypatch.setattr("voicebridge.ui.settings_window.tk.Entry", FakeWidget)
    monkeypatch.setattr("voicebridge.ui.settings_window.tk.Checkbutton", FakeWidget)
    monkeypatch.setattr("voicebridge.ui.settings_window.tk.StringVar", FakeVar)
    monkeypatch.setattr("voicebridge.ui.settings_window.tk.BooleanVar", FakeVar)
    monkeypatch.setattr("voicebridge.ui.settings_window.ttk.Combobox", FakeWidget)
    monkeypatch.setattr("voicebridge.ui.settings_window.RoundedButton", FakeWidget)


def test_cli_run_invokes_app(monkeypatch) -> None:
    called = {"run": False}

    def fake_run() -> None:
        called["run"] = True

    monkeypatch.setattr("voicebridge.app.run_app", fake_run)
    result = CliRunner().invoke(app, ["run"])
    assert result.exit_code == 0
    assert called["run"] is True


def test_cli_download_models_whisper_error(monkeypatch) -> None:
    monkeypatch.setattr(
        "voicebridge.asr.tinyasr_engine.download_default_models", lambda target: None
    )
    monkeypatch.setattr("voicebridge.asr.whisper_engine.whisper_available", lambda: True)

    def boom() -> None:
        from voicebridge.asr.whisper_engine import WhisperError

        raise WhisperError("whisper missing")

    monkeypatch.setattr("voicebridge.asr.whisper_engine.download_whisper_model", boom)
    result = CliRunner().invoke(app, ["download-models"])
    assert result.exit_code == 0
    assert "whisper missing" in result.stdout
    assert "Done." in result.stdout


def test_show_settings_uses_tk_off_macos(monkeypatch) -> None:
    called = {"tk": False}
    monkeypatch.setattr(
        "voicebridge.ui.settings_window.show_tk_settings",
        lambda: called.__setitem__("tk", True),
    )
    monkeypatch.setattr("sys.platform", "linux")
    show_settings()
    assert called["tk"] is True


def test_show_tk_settings_save_success(monkeypatch) -> None:
    stored = {"settings": None}
    _patch_tk(monkeypatch)
    monkeypatch.setattr(
        "voicebridge.ui.settings_window.load_settings",
        lambda: Settings(source_language_override="hi", audio_device=1),
    )
    monkeypatch.setattr(
        "voicebridge.audio.device_manager.probe_devices",
        lambda: [{"index": 1, "name": "Mic"}],
    )
    monkeypatch.setattr(
        "voicebridge.ui.settings_window.save_settings",
        lambda settings: stored.__setitem__("settings", settings),
    )
    monkeypatch.setattr("voicebridge.ui.settings_window.set_launch_at_login", lambda _enabled: None)
    monkeypatch.setattr(
        "voicebridge.ui.settings_window.messagebox.showinfo",
        lambda *_args, **_kwargs: None,
    )

    def on_ready(root, save) -> None:
        save()

    show_tk_settings(on_ready=on_ready)
    assert stored["settings"] is not None
    assert stored["settings"].target_language == "en"


def test_show_tk_settings_save_error(monkeypatch) -> None:
    errors: list[str] = []
    _patch_tk(monkeypatch)
    monkeypatch.setattr(
        "voicebridge.ui.settings_window.messagebox.showerror",
        lambda _title, message: errors.append(str(message)),
    )

    def on_ready(root, save) -> None:
        monkeypatch.setattr(
            "voicebridge.ui.settings_window.Settings",
            lambda **_kwargs: (_ for _ in ()).throw(ValueError("bad settings")),
        )
        save()

    show_tk_settings(on_ready=on_ready)
    assert errors
