# Quickstart

## Install

```bash
pip install -e ".[asr,whisper,translate]"
voicebridge download-models
voicebridge run
```

TinyASR 0.3 requires Python 3.12 or newer. The base package still supports Python 3.10 and 3.11 for development and tests that stub ASR.

## First run

1. Grant microphone permission when prompted.
2. On macOS, grant Accessibility and Input Monitoring to your terminal or the app.
3. Click the floating avatar, turn VoiceBridge on, focus a chat box, and speak. Text is typed directly unless preview is enabled. Recording ends after the configured silence timeout.

Default hotkey: `<ctrl>+<alt>+space`.

Argos translation uses installed language packages only. Enable package downloads in settings before the first missing pair is fetched.

## Troubleshooting matrix

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| No audio captured | Microphone permission denied or wrong input device | Allow microphone access in system settings, check `audio_device` in settings, restart the app |
| Text is transcribed but not inserted | Accessibility permission missing on macOS | Grant Accessibility to the terminal/app in Privacy and Security settings, then restart |
| Hotkey does nothing | Input Monitoring permission missing, or another app owns the shortcut | Grant Input Monitoring on macOS, or change `hotkey` in settings to an unused combination |
| Hotkey triggers the wrong app action | Shortcut conflict | Pick a distinct hotkey such as `<ctrl>+<alt>+v` |
| First run is slow | INT4 model packs are downloading | Wait for the download to finish, or run `voicebridge download-models` beforehand |
| Translation fails | Provider package or API endpoint missing | Install the `translate` extra for Argos, consent to Argos downloads in settings, or set a valid HTTPS `api_endpoint` for the API provider |
| Preview window does not appear | No display or tkinter unavailable | Text is auto-inserted as fallback; run from a desktop session for preview |
| Language shown as English unexpectedly | Language ID fell back after detector failure | Check the warning in logs or the preview banner; set a source language override if needed |
