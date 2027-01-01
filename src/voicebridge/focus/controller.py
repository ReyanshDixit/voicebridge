import threading
import time
from collections.abc import Callable

from voicebridge.config import load_settings
from voicebridge.focus.base import FocusDetector, FocusTarget
from voicebridge.focus.gating import should_listen
from voicebridge.logging_setup import get_logger

log = get_logger(__name__)


class FocusController:
    def __init__(
        self,
        detector: FocusDetector,
        on_listen: Callable[[FocusTarget], None],
        on_idle: Callable[[], None],
        poll_ms: int = 200,
        heartbeat: Callable[[], None] | None = None,
    ) -> None:
        self.detector = detector
        self.on_listen = on_listen
        self.on_idle = on_idle
        self.poll_ms = poll_ms
        self.heartbeat = heartbeat
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._listening = False
        self.last_target = FocusTarget()

    def start(self) -> None:
        if self._thread is not None:
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        thread = self._thread
        if thread is not None and thread.is_alive():
            thread.join(timeout=1.0)
        self._thread = None

    def _run(self) -> None:
        while not self._stop.is_set():
            if self.heartbeat is not None:
                self.heartbeat()
            try:
                settings = load_settings()
                target = self.detector.snapshot()
                self.last_target = target
                gated = should_listen(bool(settings.enabled), target)
            except Exception as exc:
                log.warning("focus_poll_failed", error=str(exc))
                gated = False
                target = FocusTarget()
            if gated and not self._listening:
                self._listening = True
                try:
                    self.on_listen(target)
                except Exception as exc:
                    log.warning("focus_listen_callback_failed", error=str(exc))
            elif not gated and self._listening:
                self._listening = False
                try:
                    self.on_idle()
                except Exception as exc:
                    log.warning("focus_idle_callback_failed", error=str(exc))
            elif gated and self._listening:
                try:
                    self.on_listen(target)
                except Exception as exc:
                    log.warning("focus_listen_callback_failed", error=str(exc))
            delay = max(0.15, min(0.25, self.poll_ms / 1000.0))
            self._stop.wait(delay)
            time.sleep(0)
