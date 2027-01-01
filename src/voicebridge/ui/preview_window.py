import contextlib
import sys
import tempfile
from pathlib import Path

from voicebridge.core.pipeline import PipelineResult
from voicebridge.ui.fonts import apply_script_font


def _legacy_preview_paths() -> tuple[Path, Path]:
    root = Path(tempfile.gettempdir())
    return root / "voicebridge_source.txt", root / "voicebridge_target.txt"


def _purge_legacy_preview_files() -> None:
    for path in _legacy_preview_paths():
        with contextlib.suppress(OSError):
            path.unlink(missing_ok=True)


def confirm_preview(result: PipelineResult) -> str | None:
    _purge_legacy_preview_files()
    if sys.platform == "darwin":
        return _run_appkit_preview(result)
    if not _has_tkinter():
        return result.translated_text
    return _run_preview(result)


def _has_tkinter() -> bool:
    if sys.platform == "darwin":
        return False
    try:
        import tkinter

        return tkinter is not None
    except Exception:
        return False


def _run_appkit_preview(result: PipelineResult) -> str | None:
    from voicebridge.ui.macos_ui import confirm_macos_preview

    return confirm_macos_preview(result)


def _run_preview(result: PipelineResult) -> str | None:
    import tkinter as tk
    from tkinter import ttk

    root = tk.Tk()
    root.title("VoiceBridge - Confirm")
    root.geometry("520x400")
    root.attributes("-topmost", True)

    frame = ttk.Frame(root, padding=12)
    frame.pack(fill="both", expand=True)

    if result.language_fallback:
        ttk.Label(
            frame,
            text=f"Language detection fell back to {result.source_language}",
        ).pack(anchor="w", pady=(0, 8))

    ttk.Label(frame, text="Source").pack(anchor="w")
    source_text = tk.Text(frame, height=4)
    apply_script_font(source_text, result.source_language)
    source_text.insert("1.0", result.source_text)
    source_text.pack(fill="x", pady=(2, 8))

    ttk.Label(frame, text="Translated").pack(anchor="w")
    target_text = tk.Text(frame, height=6)
    apply_script_font(target_text, result.target_language)
    target_text.insert("1.0", result.translated_text)
    target_text.pack(fill="both", expand=True, pady=(2, 8))

    outcome: dict[str, str | None] = {"value": None}

    def accept() -> None:
        outcome["value"] = target_text.get("1.0", "end").strip()
        root.destroy()

    def cancel() -> None:
        outcome["value"] = None
        root.destroy()

    buttons = ttk.Frame(frame)
    buttons.pack(fill="x")
    ttk.Button(buttons, text="Cancel", command=cancel).pack(side="right", padx=4)
    ttk.Button(buttons, text="Insert", command=accept).pack(side="right")

    root.mainloop()
    _purge_legacy_preview_files()
    return outcome["value"]
