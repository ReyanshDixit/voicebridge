import contextlib
import sys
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

    def update(self, text: str) -> None:
        with self._lock:
            self._text = text
        if sys.platform == "darwin":
            self._refresh_appkit()

    def close(self) -> None:
        self._closed.set()
        if sys.platform == "darwin":
            self._close_appkit()
            return
        root = self._root
        if root is not None:
            with contextlib.suppress(Exception):
                root.after(0, self._quit_tk)
        thread = self._thread
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=2.0)
        if thread is None or not thread.is_alive():
            self._thread = None
            self._root = None
            self._label = None

    def _quit_tk(self) -> None:
        root = self._root
        if root is None:
            return
        with contextlib.suppress(Exception):
            root.quit()
        with contextlib.suppress(Exception):
            root.destroy()

    def _start_appkit(self) -> None:
        from voicebridge.ui.macos_ui import LivePartialPanel, call_on_main

        def _show() -> None:
            if self._closed.is_set():
                self._ready.set()
                return
            panel = LivePartialPanel(language=self.language)
            panel.show(self._text or "Listening...")
            self._panel = panel
            self._ready.set()

        call_on_main(_show)
        self._ready.wait(timeout=2.0)

    def _refresh_appkit(self) -> None:
        panel = self._panel
        if panel is None:
            return
        from voicebridge.ui.macos_ui import call_on_main

        text = self._text or "Listening..."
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
            with self._lock:
                text = self._text
            label.configure(text=text or "Listening...")
            root.after(80, poll)

        root.after(80, poll)
        try:
            root.mainloop()
        except Exception:
            return
        finally:
            with contextlib.suppress(Exception):
                root.destroy()
            self._root = None
            self._label = None


def noop_partial(_: str) -> None:
    return None


PartialCallback = Callable[[str], None]
