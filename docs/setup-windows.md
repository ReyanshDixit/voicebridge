# Setup on Windows

```powershell
pip install -e ".[asr,whisper,translate,windows]"
voicebridge download-models
voicebridge run
```

Use Python 3.12 or newer so the `asr` extra can install TinyASR.

Grant microphone permission when prompted.

Run the test suite from a checkout with:

```powershell
pip install -e ".[dev,windows]"
pytest --cov=voicebridge --cov-report=term-missing --cov-fail-under=75
```

