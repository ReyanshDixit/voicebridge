import subprocess
import sys
import time

import pytest

pytestmark = pytest.mark.skipif(not sys.platform.startswith("win"), reason="Windows UI Automation")

def _read_control_text(control) -> str:
    try:
        pattern = control.GetValuePattern()
        if pattern is not None:
            value = str(pattern.Value or "")
            if value:
                return value
    except Exception:
        pass
    try:
        return str(control.GetTextPattern().DocumentRange.GetText(-1) or "")
    except Exception:
        return ""


def test_notepad_edit_control_is_detected_and_accepts_injection() -> None:
    uiautomation = pytest.importorskip("uiautomation")
    from voicebridge.context.base import Context
    from voicebridge.focus.windows import (
        WindowsFocusDetector,
        ensure_uia_thread,
        release_uia_thread,
    )
    from voicebridge.injection.windows_injector import WindowsInjector

    ensure_uia_thread()
    proc = subprocess.Popen(["notepad.exe"])
    window = None
    edit = None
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
        assert target.role in {"EditControl", "DocumentControl", "Edit", "Document"}
        WindowsInjector(paste_delay=0.15).inject("My name is reyansh", Context())
        time.sleep(0.4)
        text = _read_control_text(edit)
        if "My name is reyansh" not in text:
            document = window.DocumentControl()
            if document.Exists(1, 0.2):
                text = _read_control_text(document)
        assert "My name is reyansh" in text
    finally:
        edit = None
        window = None
        proc.kill()
        proc.wait(timeout=10)
        release_uia_thread()


def test_password_edit_is_refused() -> None:
    uiautomation = pytest.importorskip("uiautomation")
    from voicebridge.focus.gating import should_inject, should_listen
    from voicebridge.focus.windows import (
        WindowsFocusDetector,
        ensure_uia_thread,
        release_uia_thread,
    )

    ensure_uia_thread()
    proc = subprocess.Popen(
        [
            "powershell",
            "-NoProfile",
            "-Command",
            (
                "Add-Type -AssemblyName System.Windows.Forms; "
                "$f=New-Object Windows.Forms.Form; $f.Text='VoiceBridge password probe'; "
                "$f.TopMost=$true; $f.Width=360; $f.Height=140; "
                "$t=New-Object Windows.Forms.TextBox; $t.UseSystemPasswordChar=$true; "
                "$t.Width=280; $t.Left=20; $t.Top=20; $f.Controls.Add($t); "
                "$f.Add_Shown({$t.Focus()}); [void]$f.ShowDialog()"
            ),
        ]
    )
    try:
        window = uiautomation.WindowControl(searchDepth=1, SubName="VoiceBridge password probe")
        assert window.Exists(8, 0.2)
        edit = window.EditControl()
        assert edit.Exists(5, 0.2)
        window.SetActive()
        edit.SetFocus()
        edit.Click()
        time.sleep(0.4)
        target = WindowsFocusDetector().snapshot()
        assert target.secure is True
        assert target.editable is False
        assert should_listen(True, target) is False
        assert should_inject(target) is False
    finally:
        proc.kill()
        proc.wait(timeout=10)
        release_uia_thread()
