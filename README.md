# VoiceBridge

Offline voice-to-text assistant for macOS and Windows.
Speak in any language, get transcribed and translated text injected into the app you are already using.

## Quick Start

```bash
pip install -e ".[asr,translate]"
voicebridge download-models
voicebridge run
```

The `asr` extra requires Python 3.12 or newer because TinyASR 0.3 publishes wheels for that runtime.
On first run, grant microphone access. macOS also needs Accessibility and Input Monitoring.

## Features

- Offline ASR via TinyASR with built-in VAD and language ID
- Automatic language detection and translation
- Global hotkey, tray icon, settings UI
- Preview window before injection, or auto-inject mode
- Context-aware injection into the foreground application

## Tech Stack

Python 3.10+, TinyASR, sounddevice, pystray, tkinter, pynput, pyperclip, Pydantic v2, structlog, typer

## Usage

| Command | Description |
| --- | --- |
| `voicebridge run` | Start the assistant |
| `voicebridge settings` | Open settings |
| `voicebridge download-models` | Fetch TinyASR models |
| `voicebridge status` | Show configuration |
| `voicebridge version` | Print version |

## Installation

```bash
pip install -e ".[asr,translate]"
voicebridge download-models
voicebridge run
```

Optional NLLB translation needs the `nllb` extra (`transformers`, `sentencepiece`, and `torch`):

```bash
pip install -e ".[asr,translate,nllb]"
```

Argos will not download language packages until you enable that consent in settings.

## Permissions

Microphone, Accessibility (macOS), Input Monitoring (macOS).

## License

MIT

Note: argostranslate requires Python 3.10-3.12. On Intel macOS, ctranslate2 wheels only exist for older argostranslate versions; use Python 3.12 or an older argostranslate pin there.
