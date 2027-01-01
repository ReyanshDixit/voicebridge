import os
import subprocess
import time
from pathlib import Path

from voicebridge.ui.avatar import FloatingAvatar
from voicebridge.ui.avatar_state import AvatarState
from voicebridge.ui.settings_window import show_settings


def _grab(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    display = os.environ.get("DISPLAY", ":99")
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "x11grab",
            "-video_size",
            "1280x720",
            "-i",
            display,
            "-frames:v",
            "1",
            str(path),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def main() -> None:
    out = Path("/opt/cursor/artifacts")
    out.mkdir(parents=True, exist_ok=True)
    avatar = FloatingAvatar(
        on_toggle=lambda: None,
        on_settings=lambda: None,
        on_language=lambda _code: None,
        on_quit=lambda: None,
        favorites=["en", "hi", "es"],
        x=80,
        y=220,
    )
    avatar.set_state(AvatarState.ON_IDLE)
    avatar.set_partial("Listening")
    shots = {"avatar": False, "menu": False}

    def should_stop() -> bool:
        root = avatar._root
        if root is None:
            return False
        if not shots["avatar"]:
            shots["avatar"] = "pending"
            root.after(400, lambda: _grab(out / "avatar.png"))
            root.after(500, avatar.request_menu)
            return False
        if shots["avatar"] == "pending":
            if not (out / "avatar.png").exists():
                return False
            shots["avatar"] = True
            return False
        if not shots["menu"]:
            if avatar._menu is None:
                return False
            _grab(out / "avatar_menu.png")
            shots["menu"] = True
            return True
        return True

    avatar.run_forever(should_stop)
    time.sleep(0.2)

    import tkinter as tk

    original = tk.Tk.mainloop

    def fake_mainloop(self) -> None:
        self.update()
        self.after(200, lambda: _grab(out / "settings.png"))
        self.after(500, self.destroy)

    tk.Tk.mainloop = fake_mainloop
    try:
        show_settings()
    finally:
        tk.Tk.mainloop = original
    print(out / "avatar.png")
    print(out / "avatar_menu.png")
    print(out / "settings.png")


if __name__ == "__main__":
    main()
