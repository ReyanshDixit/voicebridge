import contextlib
import queue
import sys
import threading
from collections.abc import Callable
from typing import Any

from voicebridge.ui.avatar_state import AvatarState, dot_style
from voicebridge.ui.dispatch import drain_ui_queue

CORNER_RADIUS = 28
BUTTON_HEIGHT = 56
BUSINESS_FONT_FAMILY = "Segoe UI"
BUSINESS_FONT = (BUSINESS_FONT_FAMILY, 11)
MENU_WIDTH = 248
MENU_HEIGHT = 280


def business_font(size: int = 11) -> tuple[str, int]:
    if sys.platform.startswith("win"):
        return (BUSINESS_FONT_FAMILY, size)
    if sys.platform == "darwin":
        return ("Helvetica Neue", size)
    return ("DejaVu Sans", size)


def _round_rect(
    canvas: Any,
    x1: int,
    y1: int,
    x2: int,
    y2: int,
    radius: int,
    **kwargs: Any,
) -> None:
    radius = max(0, min(radius, (x2 - x1) // 2, (y2 - y1) // 2))
    canvas.create_arc(
        x1, y1, x1 + 2 * radius, y1 + 2 * radius, start=90, extent=90, style="pieslice", **kwargs
    )
    canvas.create_arc(
        x2 - 2 * radius, y1, x2, y1 + 2 * radius, start=0, extent=90, style="pieslice", **kwargs
    )
    canvas.create_arc(
        x1, y2 - 2 * radius, x1 + 2 * radius, y2, start=180, extent=90, style="pieslice", **kwargs
    )
    canvas.create_arc(
        x2 - 2 * radius, y2 - 2 * radius, x2, y2, start=270, extent=90, style="pieslice", **kwargs
    )
    canvas.create_rectangle(x1 + radius, y1, x2 - radius, y2, **kwargs)
    canvas.create_rectangle(x1, y1 + radius, x2, y2 - radius, **kwargs)


class RoundedButton:
    def __init__(
        self,
        master: Any,
        text: str,
        command: Callable[[], None] | None = None,
        width: int = 220,
        height: int = BUTTON_HEIGHT,
        bg: str = "#374151",
        fg: str = "#f9fafb",
        canvas_bg: str = "#1f2937",
    ) -> None:
        import tkinter as tk

        self.command = command
        self._text = text
        self._bg = bg
        self._fg = fg
        self._width = width
        self._height = height
        self.canvas = tk.Canvas(
            master,
            width=width,
            height=height,
            bg=canvas_bg,
            highlightthickness=0,
            bd=0,
            relief="flat",
        )
        self.canvas.bind("<Button-1>", self._on_click)
        self._draw()

    def _draw(self) -> None:
        self.canvas.delete("all")
        _round_rect(
            self.canvas,
            0,
            0,
            self._width,
            self._height,
            CORNER_RADIUS,
            fill=self._bg,
            outline=self._bg,
        )
        self.canvas.create_text(
            self._width // 2,
            self._height // 2,
            text=self._text,
            fill=self._fg,
            font=BUSINESS_FONT if sys.platform.startswith("win") else business_font(11),
        )

    def _on_click(self, _event: Any) -> None:
        if self.command is not None:
            self.command()

    def pack(self, **kwargs: Any) -> None:
        self.canvas.pack(**kwargs)

    def configure(self, **kwargs: Any) -> None:
        if "text" in kwargs:
            self._text = str(kwargs["text"])
        if "command" in kwargs:
            self.command = kwargs["command"]
        self._draw()

    def destroy(self) -> None:
        self.canvas.destroy()


class FloatingAvatar:
    def __init__(
        self,
        on_toggle: Callable[[], None],
        on_settings: Callable[[], None],
        on_language: Callable[[str], None] | None = None,
        on_quit: Callable[[], None] | None = None,
        favorites: list[str] | None = None,
        x: int | None = None,
        y: int | None = None,
        on_move: Callable[[int, int], None] | None = None,
    ) -> None:
        self.on_toggle = on_toggle
        self.on_settings = on_settings
        self.on_language = on_language
        self.on_quit = on_quit
        self.favorites = list(favorites or ["en", "hi"])
        self._x = 48 if x is None else x
        self._y = 48 if y is None else y
        self.on_move = on_move
        self._state = AvatarState.OFF
        self._partial = ""
        self._tick = 0
        self._enabled = False
        self._closed = threading.Event()
        self._ready = threading.Event()
        self._thread: threading.Thread | None = None
        self._root: Any = None
        self._canvas: Any = None
        self._menu: Any = None
        self._partial_label: Any = None
        self._menu_requested = False
        self._should_stop: Callable[[], bool] | None = None
        self._ui_queue: queue.Queue[Callable[[], None]] = queue.Queue()
        self._drag = {"x": 0, "y": 0, "moved": False}

    def start(self) -> None:
        if self._thread is not None:
            return
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        self._ready.wait(timeout=2.0)

    def run_forever(self, should_stop: Callable[[], bool] | None = None) -> None:
        from voicebridge.ui.dispatch import set_ui_loop_active

        self._should_stop = should_stop
        set_ui_loop_active(True)
        try:
            self._run()
        finally:
            set_ui_loop_active(False)

    def stop(self) -> None:
        self._closed.set()
        thread = self._thread
        if thread is not None:
            thread.join(timeout=1.5)
        self._thread = None
        self._root = None

    def set_state(self, state: AvatarState) -> None:
        self._state = state
        self._enabled = state is not AvatarState.OFF

    def set_partial(self, text: str) -> None:
        self._partial = text

    def set_favorites(self, favorites: list[str]) -> None:
        self.favorites = list(favorites)

    def request_menu(self) -> None:
        self._menu_requested = True

    def schedule(self, callback: Callable[[], None]) -> None:
        self._ui_queue.put(callback)

    def _run(self) -> None:
        try:
            import tkinter as tk
        except Exception:
            self._ready.set()
            return
        try:
            root = tk.Tk()
        except Exception:
            self._ready.set()
            return
        self._root = root
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        with contextlib.suppress(Exception):
            root.attributes("-alpha", 0.96)
        root.configure(bg="#111827")
        root.geometry(f"168x92+{self._x}+{self._y}")
        self._make_nonactivating(root)
        canvas = tk.Canvas(
            root,
            width=72,
            height=72,
            bg="#111827",
            highlightthickness=0,
            bd=0,
        )
        canvas.place(x=8, y=10)
        self._canvas = canvas
        label = tk.Label(
            root,
            text="",
            bg="#111827",
            fg="#e5e7eb",
            wraplength=80,
            justify="left",
            anchor="nw",
            font=business_font(9),
        )
        label.place(x=84, y=12, width=76, height=68)
        self._partial_label = label
        canvas.bind("<ButtonPress-1>", self._on_press)
        canvas.bind("<B1-Motion>", self._on_drag)
        canvas.bind("<ButtonRelease-1>", self._on_release)
        root.bind("<ButtonPress-1>", self._on_press)
        root.bind("<B1-Motion>", self._on_drag)
        root.bind("<ButtonRelease-1>", self._on_release)
        self._ready.set()
        self._animate()
        try:
            root.mainloop()
        except Exception:
            return

    def _make_nonactivating(self, root: Any) -> None:
        with contextlib.suppress(Exception):
            root.attributes("-takefocus", False)
        if sys.platform.startswith("win"):
            self._windows_noactivate(root)
        if sys.platform == "darwin":
            self._macos_noactivate(root)

    def _windows_noactivate(self, root: Any) -> None:
        try:
            import ctypes

            windll = ctypes.__dict__.get("windll")
            if windll is None:
                return
            hwnd = windll.user32.GetParent(root.winfo_id())
            gwl_exstyle = -20
            ws_ex_noactivate = 0x08000000
            ws_ex_toolwindow = 0x00000080
            style = windll.user32.GetWindowLongW(hwnd, gwl_exstyle)
            windll.user32.SetWindowLongW(
                hwnd,
                gwl_exstyle,
                style | ws_ex_noactivate | ws_ex_toolwindow,
            )
        except Exception:
            return

    def _macos_noactivate(self, root: Any) -> None:
        try:
            from AppKit import NSApp

            root.update_idletasks()
            for window in NSApp.windows():
                window.setStyleMask_(window.styleMask() | (1 << 7))
                window.setHidesOnDeactivate_(False)
                window.setLevel_(3)
        except Exception:
            return

    def _on_press(self, event: Any) -> None:
        self._drag = {"x": event.x_root, "y": event.y_root, "moved": False}

    def _on_drag(self, event: Any) -> None:
        root = self._root
        if root is None:
            return
        dx = event.x_root - self._drag["x"]
        dy = event.y_root - self._drag["y"]
        if abs(dx) > 3 or abs(dy) > 3:
            self._drag["moved"] = True
        self._x = max(0, self._x + dx)
        self._y = max(0, self._y + dy)
        self._drag["x"] = event.x_root
        self._drag["y"] = event.y_root
        root.geometry(f"168x92+{self._x}+{self._y}")

    def _on_release(self, event: Any) -> None:
        if self._drag.get("moved"):
            if self.on_move is not None:
                self.on_move(self._x, self._y)
            return
        self._toggle_menu()

    def _toggle_menu(self) -> None:
        if self._menu is not None:
            self._close_menu()
            return
        self._open_menu()

    def _open_menu(self) -> None:
        import tkinter as tk

        root = self._root
        if root is None:
            return
        menu = tk.Toplevel(root)
        menu.overrideredirect(True)
        menu.attributes("-topmost", True)
        menu.configure(bg="#1f2937")
        menu.geometry(f"{MENU_WIDTH}x{MENU_HEIGHT}+{self._x}+{max(0, self._y - MENU_HEIGHT - 8)}")
        self._make_nonactivating(menu)
        toggle_text = "Turn Off" if self._enabled else "Turn On"
        toggle = RoundedButton(
            menu,
            text=toggle_text,
            command=self._handle_toggle,
            width=MENU_WIDTH - 16,
            canvas_bg="#1f2937",
        )
        toggle.pack(padx=8, pady=(8, 4))
        row = tk.Frame(menu, bg="#1f2937")
        row.pack(fill="x", padx=8, pady=4)
        gear = RoundedButton(
            row,
            text="⚙",
            command=self._handle_settings,
            width=56,
            canvas_bg="#1f2937",
        )
        gear.pack(side="left")
        tk.Label(
            row,
            text="Settings",
            bg="#1f2937",
            fg="#e5e7eb",
            font=BUSINESS_FONT if sys.platform.startswith("win") else business_font(11),
        ).pack(side="left", padx=8)
        langs = tk.Frame(menu, bg="#1f2937")
        langs.pack(fill="x", padx=8, pady=4)
        for code in self.favorites[:5]:
            chip = RoundedButton(
                langs,
                text=code.upper(),
                command=self._language_command(code),
                width=56,
                canvas_bg="#1f2937",
                bg="#111827",
            )
            chip.pack(side="left", padx=2)
        if self.on_quit is not None:
            quit_button = RoundedButton(
                menu,
                text="Quit",
                command=self._handle_quit,
                width=MENU_WIDTH - 16,
                canvas_bg="#1f2937",
            )
            quit_button.pack(padx=8, pady=(4, 8))
        self._menu = menu

    def _close_menu(self) -> None:
        menu = self._menu
        self._menu = None
        if menu is not None:
            with contextlib.suppress(Exception):
                menu.destroy()

    def _handle_toggle(self) -> None:
        self._close_menu()
        self.on_toggle()

    def _handle_settings(self) -> None:
        self._close_menu()
        self.on_settings()

    def _language_command(self, code: str) -> Callable[[], None]:
        def _choose() -> None:
            self._handle_language(code)

        return _choose

    def _handle_language(self, code: str) -> None:
        self._close_menu()
        if self.on_language is not None:
            self.on_language(code)

    def _handle_quit(self) -> None:
        self._close_menu()
        if self.on_quit is not None:
            self.on_quit()

    def _animate(self) -> None:
        stop_cb = self._should_stop
        if self._closed.is_set() or (stop_cb is not None and stop_cb()):
            root = self._root
            if root is not None:
                with contextlib.suppress(Exception):
                    root.quit()
                with contextlib.suppress(Exception):
                    root.destroy()
            return
        drain_ui_queue()
        while True:
            try:
                callback = self._ui_queue.get_nowait()
            except queue.Empty:
                break
            with contextlib.suppress(Exception):
                callback()
        if self._menu_requested:
            self._menu_requested = False
            self._open_menu()
        self._tick += 1
        self._redraw()
        label = self._partial_label
        if label is not None:
            with contextlib.suppress(Exception):
                label.configure(text=self._partial)
        root = self._root
        if root is not None:
            delay = 80 if self._state is AvatarState.OFF else 50
            root.after(delay, self._animate)

    def _redraw(self) -> None:
        canvas = self._canvas
        if canvas is None:
            return
        canvas.delete("all")
        canvas.create_oval(4, 4, 68, 68, fill="#1f2937", outline="#374151")
        positions = ((24, 28), (36, 22), (48, 28), (30, 42), (42, 42))
        for index, (cx, cy) in enumerate(positions):
            radius, color = dot_style(self._state, index, self._tick)
            canvas.create_oval(
                cx - radius,
                cy - radius,
                cx + radius,
                cy + radius,
                fill=color,
                outline=color,
            )
