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


def test_macos_microphone_falls_back_when_avfoundation_fails(monkeypatch) -> None:
    monkeypatch.setattr(permissions.sys, "platform", "darwin")
    monkeypatch.delitem(sys.modules, "AVFoundation", raising=False)

    class _BrokenAVFoundation:
        def __getattr__(self, _name: str) -> object:
            raise ImportError("Library not loaded: @rpath/libswiftCoreMedia.dylib")

    monkeypatch.setitem(sys.modules, "AVFoundation", _BrokenAVFoundation())
    monkeypatch.setitem(
        sys.modules,
        "sounddevice",
        SimpleNamespace(query_devices=lambda: ["mic"]),
    )
    monkeypatch.setattr(permissions, "ensure_accessibility", lambda: True)
    monkeypatch.setattr(permissions, "ensure_input_monitoring", lambda: True)

    assert permissions.ensure_microphone() is False
    report = permissions.macos_permission_report()
    microphone = report[0]
    assert microphone.state == "unknown"
    assert microphone.granted is False
    assert "AVFoundation failed to load" in microphone.instructions
    message = permissions.missing_permission_message(report)
    assert "Microphone (unknown)" in message
    assert "AVFoundation failed to load" in message
