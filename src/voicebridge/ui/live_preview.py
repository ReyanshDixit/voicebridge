import threading
from collections.abc import Callable
from typing import Any


class LivePreview:
    def __init__(self, language: str = "en") -> None:
        self.language = language
        self._text = ""
        self._closed = threading.Event()
        self._ready = threading.Event()
        self._thread: threading.Thread | None = None
        self._root: Any = None
        self._label: Any = None

    def start(self) -> None:
        self._ready.set()

    def update(self, text: str) -> None:
        self._text = text

    def close(self) -> None:
        self._closed.set()
        thread = self._thread
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=1.0)
        self._thread = None
        self._root = None
        self._label = None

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
        self._root = root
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
        self._label = label
        self._ready.set()

        def poll() -> None:
            if self._closed.is_set():
                root.destroy()
                return
            label.configure(text=self._text or "Listening...")
            root.after(80, poll)

        root.after(80, poll)
        try:
            root.mainloop()
        except Exception:
            return


def noop_partial(_: str) -> None:
    return None


PartialCallback = Callable[[str], None]
