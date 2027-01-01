from voicebridge.ui.avatar import FloatingAvatar
from voicebridge.ui.avatar_state import AvatarState


def test_ui_lazy_exports() -> None:
    import voicebridge.ui as ui

    assert ui.confirm_preview is not None
    assert ui.show_settings is not None
    assert ui.TrayIcon is not None
    assert ui.FloatingAvatar is not None
    try:
        _ = ui.missing_export
    except AttributeError:
        missing = True
    else:
        missing = False
    assert missing is True


def test_avatar_menu_handlers() -> None:
    events: list[str] = []
    avatar = FloatingAvatar(
        on_toggle=lambda: events.append("toggle"),
        on_settings=lambda: events.append("settings"),
        on_language=lambda code: events.append(code),
        on_quit=lambda: events.append("quit"),
        favorites=["en", "hi"],
    )
    avatar.set_state(AvatarState.ON_IDLE)
    avatar._handle_toggle()
    avatar._handle_settings()
    avatar._handle_language("hi")
    avatar._handle_quit()
    command = avatar._language_command("en")
    command()
    assert events == ["toggle", "settings", "hi", "quit", "en"]


def test_settings_save_and_cli_settings(monkeypatch) -> None:
    from typer.testing import CliRunner

    from voicebridge.cli import app

    monkeypatch.setattr("voicebridge.app.run_settings_window", lambda: None)
    runner = CliRunner()
    result = runner.invoke(app, ["settings"])
    assert result.exit_code == 0
