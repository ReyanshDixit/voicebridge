import importlib
import sys

import typer
from rich.console import Console
from rich.table import Table

from voicebridge import __version__
from voicebridge.config import config_dir, load_settings, models_dir
from voicebridge.logging_setup import configure_logging

app = typer.Typer(add_completion=False, help="VoiceBridge - voice to text assistant")
console = Console()


@app.command()
def run(log_level: str = typer.Option("INFO", "--log-level")) -> None:
    from voicebridge.app import run_app

    configure_logging(log_level)
    run_app()


@app.command()
def settings() -> None:
    from voicebridge.app import run_settings_window

    run_settings_window()


@app.command()
def download_models() -> None:
    from voicebridge.asr.tinyasr_engine import download_default_models

    target = models_dir()
    console.print(f"Downloading models to {target}")
    download_default_models(target)
    console.print("Done.")


@app.command()
def status() -> None:
    s = load_settings()
    console.print(f"voicebridge {__version__}")
    console.print(f"target_language={s.target_language}")
    console.print(f"hotkey={s.hotkey}")
    console.print(f"translation_provider={s.translation_provider}")
    console.print(f"auto_inject={s.auto_inject}")


@app.command()
def doctor() -> None:
    from voicebridge.platform.permissions import ensure_all

    table = Table(title="voicebridge doctor")
    table.add_column("check")
    table.add_column("status")
    for name, ok in ensure_all().items():
        table.add_row(name, "ok" if ok else "missing")
    table.add_row("settings_path", str(config_dir() / "settings.json"))
    table.add_row("models_dir", str(models_dir()))
    for module_name in ("tinyasr", "argostranslate"):
        try:
            importlib.import_module(module_name)
            state = "importable"
        except ImportError:
            state = "not importable"
        table.add_row(module_name, state)
    console.print(table)


@app.command()
def version() -> None:
    console.print(__version__)


def main() -> None:
    if len(sys.argv) == 1:
        sys.argv.append("run")
    app()
