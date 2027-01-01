# Permissions

- Microphone: audio capture while an editable field is focused.
- Accessibility (macOS): focused-field detection and text injection.
- Input Monitoring (macOS): global hotkey detection.

On macOS, VoiceBridge checks all three at startup. Missing permissions produce a user-facing dialog and a tray notification that names the System Settings pane for each missing grant.
