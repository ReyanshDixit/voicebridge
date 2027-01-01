import sys
from types import SimpleNamespace

from voicebridge.platform import permissions


def test_ensure_microphone_success(monkeypatch) -> None:
    fake_sd = SimpleNamespace(query_devices=lambda: [])
    monkeypatch.setitem(sys.modules, "sounddevice", fake_sd)
    monkeypatch.setattr(permissions.sys, "platform", "linux")
    monkeypatch.setattr(permissions, "ensure_microphone", permissions.ensure_microphone)
    assert permissions.ensure_microphone() is True


def test_macos_permission_checks(monkeypatch) -> None:
    monkeypatch.setattr(permissions.sys, "platform", "darwin")
    monkeypatch.setitem(
        sys.modules,
        "ApplicationServices",
        SimpleNamespace(AXIsProcessTrusted=lambda: True),
    )
    monkeypatch.setitem(
        sys.modules,
        "AVFoundation",
        SimpleNamespace(
            AVCaptureDevice=SimpleNamespace(authorizationStatusForMediaType_=lambda _media: 3),
            AVMediaTypeAudio="soun",
        ),
    )
    monkeypatch.setattr(permissions, "ensure_input_monitoring", lambda: True)
    monkeypatch.setattr(permissions, "ensure_microphone", permissions.ensure_microphone)
    assert permissions.ensure_microphone() is True
    assert permissions.ensure_accessibility() is True
    assert permissions.ensure_input_monitoring() is True
    report = permissions.macos_permission_report()
    assert all(item.granted for item in report)
    assert permissions.missing_permission_message(report) == ""
