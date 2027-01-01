import runpy
import sys

import pytest

from voicebridge.platform.detector import (
    Platform,
    detect_platform,
    linux_has_x11_display,
    linux_session_is_wayland,
    linux_wayland_blocks_desktop_apis,
)


def test_detect_platform_macos_intel(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("voicebridge.platform.detector.sys.platform", "darwin")
    monkeypatch.setattr("voicebridge.platform.detector.platform.machine", lambda: "x86_64")
    assert detect_platform() is Platform.MACOS_INTEL


def test_detect_platform_macos_apple_silicon(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("voicebridge.platform.detector.sys.platform", "darwin")
    monkeypatch.setattr("voicebridge.platform.detector.platform.machine", lambda: "arm64")
    assert detect_platform() is Platform.MACOS_APPLE_SILICON
    monkeypatch.setattr("voicebridge.platform.detector.platform.machine", lambda: "aarch64")
    assert detect_platform() is Platform.MACOS_APPLE_SILICON


def test_detect_platform_windows_linux_unsupported(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("voicebridge.platform.detector.sys.platform", "win32")
    assert detect_platform() is Platform.WINDOWS
    monkeypatch.setattr("voicebridge.platform.detector.sys.platform", "linux")
    assert detect_platform() is Platform.LINUX
    monkeypatch.setattr("voicebridge.platform.detector.sys.platform", "freebsd")
    assert detect_platform() is Platform.UNSUPPORTED


def test_wayland_helpers(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("voicebridge.platform.detector.sys.platform", "linux")
    monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
    monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
    monkeypatch.delenv("DISPLAY", raising=False)
    assert linux_session_is_wayland() is True
    assert linux_has_x11_display() is False
    assert linux_wayland_blocks_desktop_apis() is True
    monkeypatch.setenv("DISPLAY", ":0")
    assert linux_wayland_blocks_desktop_apis() is False
    monkeypatch.setattr("voicebridge.platform.detector.sys.platform", "win32")
    assert linux_session_is_wayland() is False


def test_main_module_invokes_cli(monkeypatch: pytest.MonkeyPatch) -> None:
    called = {"count": 0}

    def fake_main() -> None:
        called["count"] += 1

    monkeypatch.setattr("voicebridge.cli.main", fake_main)
    monkeypatch.setattr(sys, "argv", ["voicebridge"])
    runpy.run_module("voicebridge.__main__", run_name="__main__")
    assert called["count"] == 1


def test_main_module_import_does_not_run_cli(monkeypatch: pytest.MonkeyPatch) -> None:
    called = {"count": 0}

    def fake_main() -> None:
        called["count"] += 1

    monkeypatch.setattr("voicebridge.cli.main", fake_main)
    runpy.run_module("voicebridge.__main__", run_name="voicebridge.__main__")
    assert called["count"] == 0
