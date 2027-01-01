# Changelog

## 0.2.0 - Unreleased

- Floating always-on-top avatar with On/Off, settings, and favourite language switching.
- Focus-aware listening that opens the microphone only for editable fields.
- Optional faster-whisper small backend for Hindi and other Whisper languages.
- Settings for multiple languages, microphone, silence timeout, launch at login, and preview versus direct typing.
- Injection guard for secure fields and focus changes.
- Windows instance lock now uses the `msvcrt` path, records the owner PID, refuses a second process, and recovers a stale lock file.
- Windows UI Automation reads the foreground process and Notepad Edit controls, and password fields stay blocked.
- Tk avatar and settings buttons use a 28 px radius, flat borders, and a business UI font on Windows and Linux.
- Linux focus and injection degrade with a clear message on Wayland sessions that have no X11 display.
- Tag releases publish the sdist, wheel, and a Windows PyInstaller zip. GitHub Actions are pinned by commit SHA.

## 0.1.0 - Unreleased

- Initial architecture with offline ASR, language identification, and translation pipeline.
- Global hotkey, tray icon, preview window, and context-aware text injection.
- macOS and Windows platform providers.
