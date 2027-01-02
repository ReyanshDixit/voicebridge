# Focus-aware listening

When VoiceBridge is On, it stays running, but the microphone opens only while an editable text field is focused.

## macOS

VoiceBridge reads the system-wide accessibility element and then `AXFocusedUIElement`. A field counts as editable when its role is `AXTextField`, `AXTextArea`, `AXComboBox`, or `AXSearchField`, or when `AXEditable` is true, or when `AXValue` is settable. `AXSecureTextField` is never used.

Telegram Desktop is a Qt app and may not expose its composer as `AXTextArea`. In that case VoiceBridge uses the allowlist plus heuristics: a focused element with `AXSelectedTextRange` or `AXInsertionPointLineNumber`, or an allowlisted frontmost app.

## Windows

UI Automation inspects the focused control. Edit and Document controls, or a writable Value pattern, count as editable. Password fields (`IsPassword`) are skipped.

## Allowlist

Settings include a per-app allowlist. The default list contains Telegram names. Allowlisted apps can start listening even when the accessibility tree is incomplete. That fallback can also start listening when the allowlisted app is frontmost but the caret is not in the composer. Remove an app from the list if that is too broad.

## Injection

Text is typed with clipboard paste and restore. If the focused app or element changes after recording starts, injection is cancelled. Password fields are skipped. There is no per-utterance confirmation prompt when preview is off.

## Linux

Linux is supported for development rendering. Focus detection uses the active window title and the allowlist. It is not a substitute for macOS Accessibility or Windows UI Automation.

On Wayland without an X11 `DISPLAY`, VoiceBridge cannot read the focused window. Focus detection returns a non-editable target and logs that an X11 session or XWayland with `DISPLAY` is required. Text injection raises the same limitation instead of sending paste keys.

Native Wayland is intentionally not supported. XWayland may expose X11 applications, but does not make native Wayland windows accessible. The pure-Wayland regression asserts that neither desktop observation nor clipboard/keyboard injection is attempted.
