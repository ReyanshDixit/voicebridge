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

## How recording works

VoiceBridge is push-to-talk with silence end-pointing. Press the hotkey, speak, and recording stops after `silence_seconds` of silence (default 0.65 s, range 0.3-3.0). It does not keep an always-on microphone session.

TinyASR 0.3 exposes a streaming API with partial hypotheses. While you speak, the preview path shows those partial transcripts. After silence, the committed transcript is translated and the confirm window opens.

On an 8 vCPU Linux box with Python 3.12, an 8 s English clip took about 1.3 s for ASR and 1.4 s for a separate language-ID pass when those stages ran one after another, plus about 0.1 s for Argos en-hi after warmup. The current pipeline skips language ID when the source language is fixed or TinyASR already reported a language, otherwise runs ASR and language ID together, and warms models at startup so the first utterance does not pay the model-load cost. Streaming ASR during the 8 s clip took about 1.3 s and overlapped speech, so after silence the remaining work was about 0.12 s of translation. End-to-end delay after you stop speaking is the silence timeout plus that leftover ASR/translation work.

## Features

- Offline ASR via TinyASR with built-in VAD and language ID
- Automatic language detection and translation
- Global hotkey, tray icon, settings UI
- Live partial transcripts while speaking, then a confirm window or auto-inject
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
VoiceBridge forces `ARGOS_CHUNK_TYPE=MINISBD` so Argos does not load Stanza checkpoints that fail under current PyTorch `weights_only` defaults.

## Permissions

Microphone, Accessibility (macOS), Input Monitoring (macOS).

### macOS

Grant each permission to the terminal or app that launches VoiceBridge:

1. Microphone: System Settings > Privacy & Security > Microphone
2. Accessibility: System Settings > Privacy & Security > Accessibility
3. Input Monitoring: System Settings > Privacy & Security > Input Monitoring

At startup the app checks all three. If any are missing, it shows a dialog and a tray notification with the grant path for each missing permission. Restart VoiceBridge after granting them.

## License

MIT

Note: argostranslate requires Python 3.10-3.12. On Intel macOS, ctranslate2 wheels only exist for older argostranslate versions; use Python 3.12 or an older argostranslate pin there.
