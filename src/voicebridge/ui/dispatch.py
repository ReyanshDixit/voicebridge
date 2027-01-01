import queue
import threading
from collections.abc import Callable
from typing import Any

_ui_queue: queue.Queue[tuple[Callable[[], Any], dict[str, Any], threading.Event]] = queue.Queue()
_ui_loop_active = False


def set_ui_loop_active(active: bool) -> None:
    global _ui_loop_active
    _ui_loop_active = active


def call_on_ui(callback: Callable[[], Any], timeout: float = 30.0) -> Any:
    if threading.current_thread() is threading.main_thread() or not _ui_loop_active:
        return callback()
    done = threading.Event()
    holder: dict[str, Any] = {}
    _ui_queue.put((callback, holder, done))
    if not done.wait(timeout):
        raise TimeoutError("ui callback timed out")
    if "error" in holder:
        raise holder["error"]
    return holder.get("value")


def drain_ui_queue() -> None:
    while True:
        try:
            callback, holder, done = _ui_queue.get_nowait()
        except queue.Empty:
            return
        try:
            holder["value"] = callback()
        except Exception as exc:
            holder["error"] = exc
        finally:
            done.set()
