import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from voicebridge.platform.instance_lock import (
    InstanceLock,
    default_lock_path,
    pid_is_running,
    read_lock_pid,
)


def test_default_lock_path_windows(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr("voicebridge.platform.instance_lock.sys.platform", "win32")
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    path = default_lock_path()
    assert path == tmp_path / "VoiceBridge" / "voicebridge.lock"
    assert path.parent.is_dir()


def test_default_lock_path_macos(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr("voicebridge.platform.instance_lock.sys.platform", "darwin")
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    path = default_lock_path()
    assert path.name == "voicebridge.lock"
    assert "VoiceBridge" in path.parts


def test_default_lock_path_linux(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr("voicebridge.platform.instance_lock.sys.platform", "linux")
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    path = default_lock_path()
    assert path == tmp_path / ".local" / "share" / "voicebridge" / "voicebridge.lock"


def test_read_lock_pid_handles_missing_and_invalid(tmp_path: Path) -> None:
    missing = tmp_path / "missing.lock"
    assert read_lock_pid(missing) == 0
    empty = tmp_path / "empty.lock"
    empty.write_text("", encoding="ascii")
    assert read_lock_pid(empty) == 0
    bad = tmp_path / "bad.lock"
    bad.write_text("not-a-pid", encoding="ascii")
    assert read_lock_pid(bad) == 0
    good = tmp_path / "good.lock"
    good.write_text("4242\n", encoding="ascii")
    assert read_lock_pid(good) == 4242


def test_pid_is_running_rejects_non_positive() -> None:
    assert pid_is_running(0) is False
    assert pid_is_running(-4) is False
    assert pid_is_running(os.getpid()) is True
    assert pid_is_running(999_999_999) is False


def test_instance_lock_is_exclusive(tmp_path: Path) -> None:
    path = tmp_path / "voicebridge.lock"
    first = InstanceLock(path)
    second = InstanceLock(path)
    assert first.acquire() is True
    assert second.acquire() is False
    first.release()
    assert read_lock_pid(path) == os.getpid()
    assert second.acquire() is True
    second.release()


def test_stale_lock_is_recovered(tmp_path: Path) -> None:
    path = tmp_path / "voicebridge.lock"
    path.write_text("999999999\n", encoding="ascii")
    lock = InstanceLock(path)
    assert lock.acquire() is True
    lock.release()
    assert read_lock_pid(path) == os.getpid()


def test_second_process_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "voicebridge.lock"
    lock = InstanceLock(path)
    assert lock.acquire() is True
    script = (
        "from pathlib import Path\n"
        "from voicebridge.platform.instance_lock import InstanceLock\n"
        f"lock = InstanceLock(Path(r'{path}'))\n"
        "raise SystemExit(0 if lock.acquire() else 3)\n"
    )
    completed = subprocess.run(
        [sys.executable, "-c", script],
        check=False,
        capture_output=True,
        text=True,
        timeout=20,
    )
    lock.release()
    assert completed.returncode == 3


def test_lock_released_after_holder_exits(tmp_path: Path) -> None:
    path = tmp_path / "voicebridge.lock"
    holder = (
        "import time\n"
        "from pathlib import Path\n"
        "from voicebridge.platform.instance_lock import InstanceLock\n"
        f"lock = InstanceLock(Path(r'{path}'))\n"
        "assert lock.acquire()\n"
        "time.sleep(8)\n"
    )
    proc = subprocess.Popen([sys.executable, "-c", holder])
    deadline = time.time() + 5
    while time.time() < deadline and (not path.exists() or read_lock_pid(path) == 0):
        time.sleep(0.05)
    time.sleep(0.3)
    blocked = InstanceLock(path)
    refused = blocked.acquire() is False
    proc.kill()
    proc.wait(timeout=10)
    recovered = InstanceLock(path)
    acquired = recovered.acquire()
    recovered.release()
    assert refused is True
    assert acquired is True


def test_posix_lock_with_fake_fcntl(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr("voicebridge.platform.instance_lock.sys.platform", "linux")
    held = {"locked": False}

    class FakeFcntl:
        LOCK_EX = 2
        LOCK_NB = 4
        LOCK_UN = 8

        @staticmethod
        def flock(fd: int, flags: int) -> None:
            if flags & FakeFcntl.LOCK_UN:
                held["locked"] = False
                return
            if held["locked"]:
                raise OSError("busy")
            held["locked"] = True

    monkeypatch.setitem(sys.modules, "fcntl", FakeFcntl)
    path = tmp_path / "posix.lock"
    first = InstanceLock(path)
    second = InstanceLock(path)
    assert first.acquire() is True
    assert second.acquire() is False
    first.release()
    path.write_text("999999999\n", encoding="ascii")
    held["locked"] = True
    attempts = {"count": 0}

    def flock_stale(fd: int, flags: int) -> None:
        if flags & FakeFcntl.LOCK_UN:
            held["locked"] = False
            return
        attempts["count"] += 1
        if attempts["count"] == 1:
            raise OSError("busy")
        held["locked"] = True

    FakeFcntl.flock = staticmethod(flock_stale)
    recovered = InstanceLock(path)
    assert recovered.acquire() is True
    recovered.release()


def test_windows_lock_path_with_fake_msvcrt(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr("voicebridge.platform.instance_lock.sys.platform", "win32")
    held = {"locked": False}

    class FakeMsvcrt:
        LK_NBLCK = 2
        LK_UNLCK = 0

        @staticmethod
        def locking(_fd: int, mode: int, _nbytes: int) -> None:
            if mode == FakeMsvcrt.LK_UNLCK:
                held["locked"] = False
                return
            if held["locked"]:
                raise OSError("busy")
            held["locked"] = True

    monkeypatch.setitem(sys.modules, "msvcrt", FakeMsvcrt)
    path = tmp_path / "win.lock"
    first = InstanceLock(path)
    second = InstanceLock(path)
    assert first.acquire() is True
    assert second.acquire() is False
    first.release()
    path.write_text("999999999\n", encoding="ascii")
    recovered = InstanceLock(path)
    assert recovered.acquire() is True
    recovered.release()


@pytest.mark.skipif(os.name != "nt", reason="Windows process query")
def test_windows_dead_pid_is_not_running() -> None:
    from voicebridge.platform.instance_lock import _windows_pid_is_running

    assert _windows_pid_is_running(999_999_999) is False
    assert _windows_pid_is_running(os.getpid()) is True
