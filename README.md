# VoiceBridge

Offline voice-to-text assistant for macOS and Windows.
Turn VoiceBridge on, click a chat box, speak, and the translated text is typed into that field.

## Quick Start

On macOS, install or update and launch with one command:

```bash
curl -fsSL https://raw.githubusercontent.com/ReyanshDixit/voicebridge/main/scripts/install_macos.sh | bash
```

The installer clones or fast-forwards `~/voicebridge`, creates a virtualenv with uv or python.org Python 3.12, installs the macOS extras, downloads models, prints the permission steps, and starts the app. Re-running the same command updates the checkout.

From a local checkout:

```bash
pip install -e ".[asr,whisper,translate,macos]"
voicebridge download-models
voicebridge run
```

On Windows install `.[asr,whisper,translate,windows]` instead of the macOS extra.

## Run and test

| OS | Install | Test |
| --- | --- | --- |
| Windows | `pip install -e ".[dev,windows]"` | `pytest --cov=voicebridge --cov-fail-under=75` |
| Linux | `pip install -e ".[dev]"` plus `xvfb`, `python3-tk`, and `xdotool` | `xvfb-run -a pytest --cov=voicebridge --cov-fail-under=75` |
| macOS | `pip install -e ".[dev,macos]"` | `pytest --cov=voicebridge --cov-fail-under=75` |

`voicebridge run` starts the floating Tk avatar on Windows and Linux. On macOS it starts the AppKit avatar. Linux focus detection and text injection need an X11 session. A Wayland session without `DISPLAY` logs a clear error and skips those desktop actions.

See [CONTRIBUTING.md](CONTRIBUTING.md) for the full per-OS commands.

The `asr` extra requires Python 3.12 or newer because TinyASR 0.3 publishes wheels for that runtime.
The `whisper` extra installs faster-whisper and is required for Hindi and other languages outside TinyASR's English, Spanish, Italian, and Portuguese set.

On first run, grant microphone access. macOS also needs Accessibility and Input Monitoring.

## How it works

A floating dot avatar stays on top of other windows. Click it to turn VoiceBridge on or off, open settings, or switch favourite output languages.

When VoiceBridge is On, it can stay running all day. It listens only while the keyboard focus is in an editable text field, chat box, or text area. If Telegram is focused and English is the output language, saying "mera naam reyansh hai" types `My name is reyansh` into the chat box. There is no per-use confirmation prompt when preview is off.

The microphone stays closed when VoiceBridge is Off or when no editable field is focused. Live partial transcripts appear next to the avatar while you speak. Recording ends after `silence_seconds` of silence (default 0.65 s, range 0.3-3.0).

The optional hotkey remains a manual trigger. Injection still skips password fields and cancels if focus moves to another app or element.

TinyASR covers English, Spanish, Italian, and Portuguese. Hindi and the wider language set need the Whisper extra. See [docs/languages.md](docs/languages.md) for the ASR, language-ID, and translation matrix.

## Features

- Floating always-on-top avatar with Off, On, Listening, Translating, and Error animations
- Focus-aware listening for editable fields, with a Telegram allowlist fallback
- Multiple output languages, favourite quick-switch, and Auto-detect or fixed source language
- Offline ASR via TinyASR or optional faster-whisper small
- Direct typing or an optional preview window
- Settings for microphone, silence timeout, launch at login, and allowlisted apps

## Tech Stack

Python 3.10+, TinyASR, faster-whisper, sounddevice, pystray, tkinter, pynput, pyperclip, Pydantic v2, structlog, typer

## Usage

| Command | Description |
| --- | --- |
| `voicebridge run` | Start the assistant |
| `voicebridge settings` | Open settings |
| `voicebridge download-models` | Fetch TinyASR models and the Whisper model when the extra is installed |
| `voicebridge status` | Show configuration |
| `voicebridge version` | Print version |

## Installation

```bash
pip install -e ".[asr,whisper,translate]"
voicebridge download-models
voicebridge run
```

Optional NLLB translation needs the `nllb` extra (`transformers`, `sentencepiece`, and `torch`):

```bash
pip install -e ".[asr,whisper,translate,nllb]"
```

Argos will not download language packages until you enable that consent in settings.
VoiceBridge forces `ARGOS_CHUNK_TYPE=MINISBD` so Argos does not load Stanza checkpoints that fail under current PyTorch `weights_only` defaults.

## Privacy

- Audio is captured only while VoiceBridge is On and an editable field is focused. The avatar animation is the visible microphone indicator.
- Recordings, partial transcripts, and translations stay in memory for the current utterance. VoiceBridge does not write audio or transcripts to disk.
- Logs redact transcript fields and API keys.
- Password and secure text fields are detected and skipped.
- Settings files use private permissions and recover to defaults if the file is corrupt.

## macOS app

A py2app config lives in `packaging/macos`. It sets `NSMicrophoneUsageDescription` and the Accessibility usage strings.

```bash
./scripts/build_macos_app.sh
```

Launch at login can be enabled in settings. On macOS that writes a LaunchAgent. On Windows it writes a Run key.

## Permissions

Microphone, Accessibility (macOS), Input Monitoring (macOS).

### macOS

Grant each permission to the terminal or app that launches VoiceBridge:

1. Microphone: System Settings > Privacy & Security > Microphone
2. Accessibility: System Settings > Privacy & Security > Accessibility
3. Input Monitoring: System Settings > Privacy & Security > Input Monitoring

At startup the app checks all three. If any are missing, it shows a dialog and a tray notification with the grant path for each missing permission. Restart VoiceBridge after granting them.

Focus detection details are in [docs/focus.md](docs/focus.md). Telegram Desktop may not expose its composer as a standard text area, so the allowlist fallback is used.

## License

MIT

Note: argostranslate requires Python 3.10-3.12. On Intel macOS, ctranslate2 wheels only exist for older argostranslate versions; use Python 3.12 or an older argostranslate pin there.
