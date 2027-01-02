import contextlib
import sys
import threading
from collections.abc import Callable
from typing import Any

STAGE_LABELS: tuple[str, ...] = ("Listening", "Transcribing", "Detecting", "Translating")


def normalize_stage(stage: str | None) -> str:
    value = (stage or "").strip()
    for label in STAGE_LABELS:
        if value.lower() == label.lower():
            return label
    return value or "Listening"


def format_live_preview(stage: str, text: str) -> str:
    label = normalize_stage(stage)
    cleaned = (text or "").strip()
    if cleaned:
        return f"{label}: {cleaned}"
    return f"{label}..."


class LivePreview:
    def __init__(self, language: str = "en", stage: str = "Listening") -> None:
        self.language = language
        self._stage = normalize_stage(stage)
        self._text = ""
        self._closed = threading.Event()
        self._ready = threading.Event()
        self._thread: threading.Thread | None = None
        self._panel: Any = None
        self._lock = threading.Lock()

    def start(self) -> None:
        if sys.platform == "darwin":
            self._start_appkit()
            return
        if self._thread is not None:
            return
        self._closed.clear()
        self._ready.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        self._ready.wait(timeout=2.0)

    @property
    def stage(self) -> str:
        with self._lock:
            return self._stage

    def update(self, text: str) -> None:
        with self._lock:
            self._text = text
        if sys.platform == "darwin":
            self._refresh_appkit()

    def set_stage(self, stage: str) -> None:
        normalized = normalize_stage(stage)
        with self._lock:
            if normalized == self._stage:
                return
            self._stage = normalized
        if sys.platform == "darwin":
            self._refresh_appkit()

    def close(self) -> None:
        self._closed.set()
        if sys.platform == "darwin":
            self._close_appkit()
            return
        thread = self._thread
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=1.0)
        if thread is None or not thread.is_alive():
            self._thread = None

    def _start_appkit(self) -> None:
        from voicebridge.ui.macos_ui import LivePartialPanel, call_on_main

        def _show() -> None:
            if self._closed.is_set():
                self._ready.set()
                return
            panel = LivePartialPanel(language=self.language)
            with self._lock:
                panel.show(format_live_preview(self._stage, self._text))
            self._panel = panel
            self._ready.set()

        call_on_main(_show)
        self._ready.wait(timeout=2.0)

    def _refresh_appkit(self) -> None:
        panel = self._panel
        if panel is None:
            return
        from voicebridge.ui.macos_ui import call_on_main

        with self._lock:
            text = format_live_preview(self._stage, self._text)
        call_on_main(lambda: panel.show(text))

    def _close_appkit(self) -> None:
        panel = self._panel
        self._panel = None
        if panel is None:
            return
        from voicebridge.ui.macos_ui import call_on_main

        call_on_main(panel.close)

    def _run(self) -> None:
        try:
            import tkinter as tk

            from voicebridge.ui.fonts import apply_script_font
        except Exception:
            self._ready.set()
            return
        try:
            root = tk.Tk()
        except Exception:
            self._ready.set()
            return
        # Tcl must destroy the interpreter on the thread that created it.
        # Keep widgets local and avoid a recursive closure retaining them until GC.
        try:
            root.title("VoiceBridge - Listening")
            root.geometry("520x180")
            root.attributes("-topmost", True)
            label = tk.Label(
                root,
                text="Listening...",
                wraplength=480,
                justify="left",
                anchor="nw",
            )
            apply_script_font(label, self.language, size=13)
            label.pack(fill="both", expand=True, padx=12, pady=12)
            self._ready.set()
            root.after(80, self._poll, root, label)
            root.mainloop()
        except tk.TclError:
            return
        finally:
            with contextlib.suppress(tk.TclError):
                root.destroy()
            self._ready.set()

    def _poll(self, root: Any, label: Any) -> None:
        if self._closed.is_set():
            root.quit()
            return
        with self._lock:
            stage = self._stage
            text = format_live_preview(stage, self._text)
        label.configure(text=text)
        root.title(f"VoiceBridge - {stage}")
        root.after(80, self._poll, root, label)


def noop_partial(_: str) -> None:
    return None


PartialCallback = Callable[[str], None]
