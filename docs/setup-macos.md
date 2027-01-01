# Setup on macOS

```bash
pip install -e ".[asr,translate]"
voicebridge download-models
voicebridge run
```

Use Python 3.12 or newer so the `asr` extra can install TinyASR.

Grant each permission to the terminal or packaged app:

1. Microphone: System Settings > Privacy & Security > Microphone
2. Accessibility: System Settings > Privacy & Security > Accessibility
3. Input Monitoring: System Settings > Privacy & Security > Input Monitoring

VoiceBridge checks these at startup and shows a dialog plus tray notification for any that are missing. Restart the app after granting them.
