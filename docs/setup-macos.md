# Setup on macOS

```bash
pip install -e ".[asr,translate]"
voicebridge download-models
voicebridge run
```

Use Python 3.12 or newer so the `asr` extra can install TinyASR.

Grant Microphone, Accessibility, and Input Monitoring permissions when prompted.
