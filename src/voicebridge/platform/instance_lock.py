import contextlib
import importlib
import os
import sys
from pathlib import Path
from typing import Any

from voicebridge.logging_setup import get_logger

log = get_logger(__name__)

_STILL_ACTIVE = 259
_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
_WINDOWS_LOCK_OFFSET = 1024


def default_lock_path() -> Path:
    if sys.platform == "darwin":
        directory = Path.home() / "Library" / "Application Support" / "VoiceBridge"
    elif sys.platform.startswith("win"):
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        directory = Path(base) / "VoiceBridge"
    else:
        directory = Path.home() / ".local" / "share" / "voicebridge"
    directory.mkdir(parents=True, exist_ok=True)
    return directory / "voicebridge.lock"


def read_lock_pid(path: Path) -> int:
    try:
        raw = path.read_text(encoding="ascii", errors="ignore").replace("\x00", "").strip()
    except PermissionError:
        return -1
    except OSError:
        return 0
    if not raw:
        return 0
    token = raw.split()[0]
    try:
        return int(token)
    except ValueError:
        return 0


def pid_is_running(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        return _windows_pid_is_running(pid)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def _windows_pid_is_running(pid: int) -> bool:
    try:
        import ctypes

        windll = getattr(ctypes, "windll", None)
        if windll is None:
            return False
        kernel32 = windll.kernel32
        handle = kernel32.OpenProcess(_PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
        if not handle:
            return False
        exit_code = ctypes.c_ulong()
        ok = kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code))
        kernel32.CloseHandle(handle)
        if not ok:
            return True
        return int(exit_code.value) == _STILL_ACTIVE
    except Exception:
        return False


class InstanceLock:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or default_lock_path()
        self._fd: int | None = None
        self._handle: Any = None

    def acquire(self) -> bool:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if sys.platform.startswith("win"):
            return self._acquire_windows()
        return self._acquire_posix()

    def release(self) -> None:
        if self._fd is not None:
            with contextlib.suppress(OSError):
                fcntl = importlib.import_module("fcntl")
                fcntl.flock(self._fd, fcntl.LOCK_UN)
            with contextlib.suppress(OSError):
                os.close(self._fd)
            self._fd = None
        handle = self._handle
        self._handle = None
        if handle is not None:
            with contextlib.suppress(OSError):
                handle.seek(_WINDOWS_LOCK_OFFSET)
                msvcrt = importlib.import_module("msvcrt")
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            with contextlib.suppress(OSError):
                handle.close()

    def _acquire_posix(self) -> bool:
        fcntl = importlib.import_module("fcntl")

        fd = os.open(self.path, os.O_CREAT | os.O_RDWR, 0o644)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(fd)
            if self._stale_lock_can_be_recovered():
                return self._acquire_posix_after_stale()
            log.warning("instance_already_running", path=str(self.path))
            return False
        os.ftruncate(fd, 0)
        os.write(fd, str(os.getpid()).encode("ascii"))
        self._fd = fd
        return True

    def _acquire_posix_after_stale(self) -> bool:
        fcntl = importlib.import_module("fcntl")
        fd = os.open(self.path, os.O_CREAT | os.O_RDWR, 0o644)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(fd)
            log.warning("instance_already_running", path=str(self.path))
            return False
        os.ftruncate(fd, 0)
        os.write(fd, str(os.getpid()).encode("ascii"))
        self._fd = fd
        log.warning("stale_instance_lock_recovered", path=str(self.path))
        return True

    def _acquire_windows(self) -> bool:
        if self._try_windows_lock():
            return True
        if self._stale_lock_can_be_recovered() and self._try_windows_lock():
            log.warning("stale_instance_lock_recovered", path=str(self.path))
            return True
        log.warning("instance_already_running", path=str(self.path))
        return False

    def _try_windows_lock(self) -> bool:
        if not self.path.exists():
            self.path.touch()
        handle = self.path.open("r+b")
        try:
            self._ensure_lock_region(handle)
            msvcrt = importlib.import_module("msvcrt")
            handle.seek(_WINDOWS_LOCK_OFFSET)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            handle.close()
            return False
        self._write_pid(handle)
        self._handle = handle
        return True

    def _ensure_lock_region(self, handle: Any) -> None:
        handle.seek(0, os.SEEK_END)
        size = handle.tell()
        needed = _WINDOWS_LOCK_OFFSET + 1
        if size < needed:
            handle.write(b"\0" * (needed - size))
            handle.flush()
        handle.seek(0)

    def _write_pid(self, handle: Any) -> None:
        payload = f"{os.getpid()}\n".encode("ascii")
        handle.seek(0)
        handle.write(payload)
        handle.flush()
        handle.seek(0)

    def _stale_lock_can_be_recovered(self) -> bool:
        pid = read_lock_pid(self.path)
        if pid < 0:
            return False
        return not (pid and pid_is_running(pid))
