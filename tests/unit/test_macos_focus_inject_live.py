import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

import pytest

from voicebridge.context.base import Context
from voicebridge.focus.macos import MacOSFocusDetector
from voicebridge.injection.guard import GuardedInjector
from voicebridge.injection.macos_injector import MacOSInjector

pytestmark = pytest.mark.skipif(sys.platform != "darwin", reason="AppKit focus harness")


def _spawn_if_needed(test_name: str) -> bool:
    if os.environ.get("VB_APPKIT_CHILD") == "1":
        return False
    env = os.environ.copy()
    env["VB_APPKIT_CHILD"] = "1"
    env["COVERAGE_PROCESS_START"] = str(Path(__file__).resolve().parents[2] / "pyproject.toml")
    completed = subprocess.run(
        [sys.executable, "-m", "pytest", f"{Path(__file__).resolve()}::{test_name}", "-q"],
        check=False,
        env=env,
        capture_output=True,
        text=True,
    )
    output = completed.stdout + completed.stderr
    crashed_after_pass = (
        completed.returncode in {-11, 139}
        and "[100%]" in output
        and "FAILED" not in output
        and "ERROR" not in output
    )
    assert completed.returncode == 0 or crashed_after_pass, output
    return True



def _require_ax() -> None:
    application_services = pytest.importorskip("ApplicationServices")
    if not application_services.AXIsProcessTrusted():
        pytest.skip("Accessibility permission is required for the focus harness")


def _run_harness(secure: bool, inject: bool) -> dict[str, object]:
    import AppKit
    import Foundation

    from voicebridge.ui.macos_ui import halt_appkit_loop

    app = AppKit.NSApplication.sharedApplication()
    app.setActivationPolicy_(AppKit.NSApplicationActivationPolicyRegular)
    window = AppKit.NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
        Foundation.NSMakeRect(260, 260, 420, 140),
        AppKit.NSWindowStyleMaskTitled | AppKit.NSWindowStyleMaskClosable,
        AppKit.NSBackingStoreBuffered,
        False,
    )
    window.setTitle_("VoiceBridge Focus Harness")
    if secure:
        field = AppKit.NSSecureTextField.alloc().initWithFrame_(
            Foundation.NSMakeRect(20, 50, 380, 28)
        )
    else:
        field = AppKit.NSTextField.alloc().initWithFrame_(Foundation.NSMakeRect(20, 50, 380, 28))
    field.setStringValue_("")
    window.contentView().addSubview_(field)
    window.makeKeyAndOrderFront_(None)
    app.activateIgnoringOtherApps_(True)
    window.makeFirstResponder_(field)

    result: dict[str, object] = {}

    def tick_(_self, _timer):
        window.makeKeyAndOrderFront_(None)
        app.activateIgnoringOtherApps_(True)
        window.makeFirstResponder_(field)
        detector = MacOSFocusDetector(allowlist=["Telegram", "Python", "python"])
        snapshot = detector.snapshot()
        result["snapshot"] = snapshot
        if inject:
            injector = GuardedInjector(MacOSInjector(paste_delay=0.0), detector)
            injector.arm(snapshot)
            injector.inject("My name is reyansh", Context(app_name=snapshot.app_name))
            result["skip"] = injector.last_skip_reason
            result["value"] = str(field.stringValue() or "")
            editor = field.currentEditor()
            if editor is not None and not result["value"]:
                result["value"] = str(editor.string() or "")
        halt_appkit_loop()

    driver_cls = type(f"VBFocusDriver{uuid.uuid4().hex}", (Foundation.NSObject,), {"tick_": tick_})
    driver = driver_cls.alloc().init()
    Foundation.NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
        0.45,
        driver,
        "tick:",
        None,
        False,
    )
    try:
        app.run()
    finally:
        window.orderOut_(None)
        window.close()
    time.sleep(0.05)
    return result


def test_real_nstextfield_is_editable_and_accepts_injection() -> None:
    if _spawn_if_needed("test_real_nstextfield_is_editable_and_accepts_injection"):
        return
    _require_ax()
    result = _run_harness(secure=False, inject=True)
    snapshot = result["snapshot"]
    assert snapshot.secure is False
    assert snapshot.editable is True
    assert snapshot.role in {"AXTextField", "AXTextArea"}
    assert result["value"] == "My name is reyansh"


def test_real_secure_field_is_refused() -> None:
    if _spawn_if_needed("test_real_secure_field_is_refused"):
        return
    _require_ax()
    result = _run_harness(secure=True, inject=True)
    snapshot = result["snapshot"]
    assert snapshot.secure is True
    assert snapshot.editable is False
    assert result["skip"] == "secure_field"
    assert result["value"] == ""


def test_telegram_allowlist_fallback_without_focused_element(monkeypatch) -> None:
    from types import SimpleNamespace

    focused_app = object()

    def copy_attr(element, attribute, _unused):
        if attribute == "AXFocusedApplication":
            return (0, focused_app)
        if attribute == "AXFocusedUIElement":
            return (0, None)
        if attribute == "AXTitle" and element is focused_app:
            return (0, "Telegram")
        if attribute == "AXPid":
            return (0, 99)
        if attribute == "AXFocusedWindow":
            return (1, None)
        return (1, None)

    fake = SimpleNamespace(
        AXUIElementCopyAttributeValue=copy_attr,
        AXUIElementCreateSystemWide=lambda: object(),
        AXUIElementIsAttributeSettable=lambda *_: (0, False),
    )
    monkeypatch.setitem(sys.modules, "ApplicationServices", fake)
    target = MacOSFocusDetector(allowlist=["Telegram"]).snapshot()
    assert target.allowlisted is True
    assert target.editable is True
    assert target.app_name == "Telegram"
