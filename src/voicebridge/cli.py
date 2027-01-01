import sys

import typer
from rich.console import Console

from voicebridge import __version__
from voicebridge.config import load_settings, models_dir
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
    from voicebridge.asr.tinyasr_engine import ASRError, download_default_models
    from voicebridge.asr.whisper_engine import (
        WhisperError,
        download_whisper_model,
        whisper_available,
    )

    target = models_dir()
    console.print(f"Downloading models to {target}")
    try:
        download_default_models(target)
    except ASRError as exc:
        console.print(str(exc))
    if whisper_available():
        try:
            download_whisper_model()
        except WhisperError as exc:
            console.print(str(exc))
    console.print("Done.")


@app.command()
def status() -> None:
    s = load_settings()
    console.print(f"voicebridge {__version__}")
    console.print(f"enabled={s.enabled}")
    console.print(f"target_language={s.target_language}")
    console.print(f"source_language={s.source_language_override or 'auto'}")
    console.print(f"favorite_languages={','.join(s.favorite_languages)}")
    console.print(f"hotkey={s.hotkey}")
    console.print(f"translation_provider={s.translation_provider}")
    console.print(f"auto_inject={s.auto_inject}")
    console.print(f"asr_backend={s.asr_backend}")


@app.command()
def version() -> None:
    console.print(__version__)


def main() -> None:
    if len(sys.argv) == 1:
        sys.argv.append("run")
    app()
