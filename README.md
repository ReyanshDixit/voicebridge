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

`voicebridge run` starts the floating Tk avatar on Windows and Linux. On macOS it starts the AppKit avatar. Linux is a development/X11 target only. Native Wayland focus detection and injection are out of scope; a session without `DISPLAY` fails closed, without reading the active window or sending paste keys. XWayland is limited to X11-visible apps and is not native Wayland support.

See [CONTRIBUTING.md](CONTRIBUTING.md) for the full per-OS commands.

Use Python 3.12 for the full speech and translation workflow. Python 3.10–3.12 is the base-package test matrix; TinyASR 0.3 needs 3.12 or newer.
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

## Tested support and release status

| Environment | Automated coverage | Release qualification |
| --- | --- | --- |
| macOS Intel / Apple Silicon, Python 3.10–3.12 | Unit and AppKit loop matrix; unsigned app build | Physical microphone and permission grants, signed/notarized app and installed desktop injection pending |
| Windows x64, Python 3.10–3.12 | Unit matrix and Notepad UI Automation fixture | Signed binary and clean installed physical-device workflow pending |
| Linux/X11, Python 3.10–3.12 | Unit matrix and Xvfb UI | Development scope, not a native Wayland desktop product |
| Python 3.12 model extras | Wheel install and recorded English/Hindi eval matrix; Intel Argos en-hi smoke | Real-time microphone and mixed-language accuracy depend on device and model |

The Intel macOS Python 3.12 translation extra uses the tested Argos 1.11.0 / CTranslate2 4.9.5 combination. Intel PyObjC uses a matched 12.x dependency family because the 13.x CoreMedia wheel can fail to load on Intel. The installer installs the speech and translation extras, then downloads models; Hindi needs faster-whisper and its downloaded model. Argos language pairs require an installed translation package, with user consent for downloads. See [Language coverage](docs/languages.md).

No signed or notarized release has been qualified. The unsigned CI artifacts are build checks, not proof of a distributable app. The release checklist below must pass before publishing a release.

- Clean install the built wheel and run the model setup and recorded-speech evaluation on each supported OS/architecture.
- On physical Macs, personally grant Microphone, Accessibility and Input Monitoring, restart, verify real speech and insertion in a harmless editor, then deny/revoke permissions and verify that the microphone and injection stop safely.
- On Windows, verify actual microphone input and editable-field injection, including password-field rejection and focus changes. On Linux, verify only the supported X11 scope.
- Build and sign each macOS architecture with an authorized Developer ID Application identity, notarize with `notarytool`, staple and verify via `codesign --verify --deep --strict` and `spctl --assess --type execute`. Check Windows code signing and installation separately. Signing/notarization require the maintainer's legitimate credentials; CI's unsigned builds do not qualify.
- Retain exact commit, artifact checksums, OS/Python versions and observed results. Do not publish a tag or release until the above release checks pass.

## License

MIT
