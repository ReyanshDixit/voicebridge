# Security

VoiceBridge requires microphone permission for capture. On macOS it also requires Accessibility and Input Monitoring permissions for global hotkeys and text injection.

Settings are stored locally under the platform user config directory for `voicebridge`. Models are stored under the platform user data directory for `voicebridge`.

Only one VoiceBridge process can run at a time. The instance lock file lives in the platform user data directory and records the owner PID. A second process is refused. A leftover lock whose owner is gone is recovered on the next start.

Password and other secure fields are detected through UI Automation on Windows and are never used as injection targets. Linux Wayland sessions without an X11 display cannot inspect focus or paste text; VoiceBridge logs that limitation and skips those actions.

CI pins GitHub Actions to commit SHAs, grants least-privilege workflow permissions, and runs `pip-audit` against installed dependencies. Pillow 13.0.0 reports CVE-2026-137940. The upstream fix is scheduled for Pillow 13.1.0, which was not published when this audit exception was added.

Report vulnerabilities privately through GitHub Security Advisories for this repository. Do not open public issues for security reports.
