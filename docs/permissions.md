# Permissions

- Microphone: audio capture.
- Accessibility (macOS): text injection into the foreground application.
- Input Monitoring (macOS): global hotkey detection.

On macOS, VoiceBridge checks all three at startup. Missing permissions produce a user-facing dialog and a tray notification that names the System Settings pane for each missing grant.
