import subprocess
import sys

import pytest

from voicebridge.platform.permissions import (
    ensure_accessibility,
    ensure_input_monitoring,
    ensure_microphone,
    macos_permission_report,
)
from voicebridge.platform.settings_urls import PERMISSION_PANES, open_permission_pane

pytestmark = pytest.mark.skipif(sys.platform != "darwin", reason="macOS permission APIs")


def test_live_permission_checks_return_booleans() -> None:
    microphone = ensure_microphone()
    accessibility = ensure_accessibility()
    monitoring = ensure_input_monitoring()
    assert microphone in {True, False}
    assert accessibility in {True, False}
    assert monitoring in {True, False}
    report = macos_permission_report()
    assert [item.name for item in report] == [
        "Microphone",
        "Accessibility",
        "Input Monitoring",
    ]
    assert all(item.granted in {True, False} for item in report)


def test_microphone_uses_avfoundation_status() -> None:
    try:
        import AVFoundation

        status = int(
            AVFoundation.AVCaptureDevice.authorizationStatusForMediaType_(
                AVFoundation.AVMediaTypeAudio
            )
        )
    except Exception:
        report = macos_permission_report()
        microphone = report[0]
        assert microphone.state == "unknown"
        assert microphone.granted is False
        assert "AVFoundation failed to load" in microphone.instructions
        assert ensure_microphone() is False
        return
    assert ensure_microphone() is (status == 3)
    report = macos_permission_report()
    assert report[0].state in {"granted", "needed"}


def test_accessibility_matches_ax_trust() -> None:
    application_services = pytest.importorskip("ApplicationServices")
    assert ensure_accessibility() is bool(application_services.AXIsProcessTrusted())


def test_input_monitoring_matches_iohid() -> None:
    import ctypes
    import ctypes.util

    lib_path = ctypes.util.find_library("IOKit")
    assert lib_path
    iokit = ctypes.cdll.LoadLibrary(lib_path)
    iokit.IOHIDCheckAccess.restype = ctypes.c_uint32
    iokit.IOHIDCheckAccess.argtypes = [ctypes.c_uint32]
    granted = int(iokit.IOHIDCheckAccess(1)) == 0
    assert ensure_input_monitoring() is granted


def test_permission_urls_are_systempreferences_links() -> None:
    for name, urls in PERMISSION_PANES.items():
        assert urls
        for url in urls:
            assert url.startswith("x-apple.systempreferences:")
        assert open_permission_pane(name) is True
        completed = subprocess.run(
            ["open", urls[0]],
            check=False,
            capture_output=True,
            text=True,
        )
        if completed.returncode != 0:
            completed = subprocess.run(
                ["open", urls[-1]],
                check=False,
                capture_output=True,
                text=True,
            )
        assert completed.returncode == 0
