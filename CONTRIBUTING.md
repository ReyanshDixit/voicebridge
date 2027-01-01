# Contributing

- No comments in Python code.
- No docstrings.
- One public class per file.
- `make lint && make type && make test` must pass.
- Use conventional commits.

## Run and test by operating system

### Windows

```powershell
pip install -e ".[dev,windows]"
ruff check src tests
mypy src
pytest --cov=voicebridge --cov-report=term-missing --cov-fail-under=75
```

Install the runtime extras and start the Tk avatar:

```powershell
pip install -e ".[asr,whisper,translate,windows]"
voicebridge download-models
voicebridge run
```

Windows UI Automation needs the `windows` extra (`uiautomation` and `comtypes`). The `windows-e2e` CI job runs `tests/integration/test_windows_notepad.py` for live Notepad injection and password-field refusal.

### Linux

Linux uses the Tk fallback UI. Focus and injection need an X11 display. Pure Wayland sessions log a clear error and refuse focus detection and paste injection.

```bash
sudo apt-get install -y xvfb python3-tk libportaudio2 xdotool wmctrl
pip install -e ".[dev]"
ruff check src tests
mypy src
xvfb-run -a pytest --cov=voicebridge --cov-report=term-missing --cov-fail-under=75
```

Start the assistant under Xvfb:

```bash
pip install -e ".[asr,whisper,translate]"
voicebridge download-models
xvfb-run -a voicebridge run
```

### macOS

```bash
pip install -e ".[dev,macos]"
ruff check src tests
mypy src
pytest --cov=voicebridge --cov-report=term-missing --cov-fail-under=75
```

```bash
pip install -e ".[asr,whisper,translate,macos]"
voicebridge download-models
voicebridge run
```

Grant Microphone, Accessibility, and Input Monitoring before the first run.
