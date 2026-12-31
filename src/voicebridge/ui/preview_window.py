import subprocess
import sys
import tempfile
from pathlib import Path

from voicebridge.core.pipeline import PipelineResult


def confirm_preview(result: PipelineResult) -> str | None:
    source_path = Path(tempfile.gettempdir()) / "voicebridge_source.txt"
    target_path = Path(tempfile.gettempdir()) / "voicebridge_target.txt"
    source_path.write_text(result.source_text, encoding="utf-8")
    target_path.write_text(result.translated_text, encoding="utf-8")
    if not _has_tkinter():
        return result.translated_text
    return _run_preview(source_path, target_path)


def _has_tkinter() -> bool:
    try:
        import tkinter  # noqa: F401
        return True
    except Exception:
        return False


def _run_preview(source_path: Path, target_path: Path) -> str | None:
    import tkinter as tk
    from tkinter import ttk

    root = tk.Tk()
    root.title("VoiceBridge - Confirm")
    root.geometry("520x360")
    root.attributes("-topmost", True)

    frame = ttk.Frame(root, padding=12)
    frame.pack(fill="both", expand=True)

    ttk.Label(frame, text="Source").pack(anchor="w")
    source_text = tk.Text(frame, height=4)
    source_text.insert("1.0", source_path.read_text(encoding="utf-8"))
    source_text.pack(fill="x", pady=(2, 8))

    ttk.Label(frame, text="Translated").pack(anchor="w")
    target_text = tk.Text(frame, height=6)
    target_text.insert("1.0", target_path.read_text(encoding="utf-8"))
    target_text.pack(fill="both", expand=True, pady=(2, 8))

    result: dict[str, str | None] = {"value": None}

    def accept() -> None:
        result["value"] = target_text.get("1.0", "end").strip()
        root.destroy()

    def cancel() -> None:
        result["value"] = None
        root.destroy()

    buttons = ttk.Frame(frame)
    buttons.pack(fill="x")
    ttk.Button(buttons, text="Cancel", command=cancel).pack(side="right", padx=4)
    ttk.Button(buttons, text="Insert", command=accept).pack(side="right")

    root.mainloop()
    return result["value"]
