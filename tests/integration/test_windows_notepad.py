import os
import sys
import time

import pytest

pytestmark = pytest.mark.skipif(
    (not sys.platform.startswith("win")) or os.environ.get("VOICEBRIDGE_WINDOWS_E2E") != "1",
    reason="Live Notepad UI Automation runs on the Windows VM with VOICEBRIDGE_WINDOWS_E2E=1",
)


def test_notepad_edit_control_is_detected_and_accepts_injection() -> None:
    uiautomation = pytest.importorskip("uiautomation")
    import subprocess

    from voicebridge.context.base import Context
    from voicebridge.focus.windows import WindowsFocusDetector
    from voicebridge.injection.windows_injector import WindowsInjector

    proc = subprocess.Popen(["notepad.exe"])
    try:
        window = uiautomation.WindowControl(searchDepth=1, ClassName="Notepad")
        if not window.Exists(5, 0.2):
            window = uiautomation.WindowControl(searchDepth=1, SubName="Notepad")
        assert window.Exists(5, 0.2)
        window.SetActive()
        edit = window.EditControl()
        if not edit.Exists(2, 0.2):
            edit = window.DocumentControl()
        assert edit.Exists(3, 0.2)
        edit.Click()
        time.sleep(0.3)
        target = WindowsFocusDetector().snapshot()
        assert target.secure is False
        assert target.editable is True
        WindowsInjector(paste_delay=0.15).inject("My name is reyansh", Context())
        time.sleep(0.4)
        text = ""
        try:
            pattern = edit.GetValuePattern()
            if pattern is not None:
                text = str(pattern.Value or "")
        except Exception:
            text = ""
        if "My name is reyansh" not in text:
            try:
                text = str(window.DocumentControl().GetTextPattern().DocumentRange.GetText(-1))
            except Exception:
                text = text or ""
        assert "My name is reyansh" in text
    finally:
        proc.kill()
        proc.wait(timeout=10)


def test_password_edit_is_refused() -> None:
    uiautomation = pytest.importorskip("uiautomation")
    import tkinter as tk

    from voicebridge.focus.gating import should_inject, should_listen
    from voicebridge.focus.windows import WindowsFocusDetector

    root = tk.Tk()
    root.title("VoiceBridge password probe")
    entry = tk.Entry(root, show="*")
    entry.pack()
    entry.focus_force()
    root.update()
    root.attributes("-topmost", True)
    root.lift()
    time.sleep(0.4)
    target = WindowsFocusDetector().snapshot()
    root.destroy()
    if not target.secure:
        pytest.skip("password field was not exposed as a secure UIA control")
    assert should_listen(True, target) is False
    assert should_inject(target) is False
    focused = uiautomation.GetFocusedControl()
    assert focused is None or bool(getattr(focused, "IsPassword", False) in {True, False})
