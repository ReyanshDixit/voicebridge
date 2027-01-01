import contextlib
import importlib
import os
import sys
from pathlib import Path
from typing import Any

from voicebridge.logging_setup import get_logger

log = get_logger(__name__)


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
                handle.close()

    def _acquire_posix(self) -> bool:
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
        return True

    def _acquire_windows(self) -> bool:
        handle = self.path.open("a+b")
        try:
            msvcrt = importlib.import_module("msvcrt")
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            handle.close()
            log.warning("instance_already_running", path=str(self.path))
            return False
        self._handle = handle
        return True
