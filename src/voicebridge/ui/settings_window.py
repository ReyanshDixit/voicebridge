import tkinter as tk
from tkinter import messagebox, ttk

from voicebridge.config import load_settings, save_settings
from voicebridge.settings.schema import Settings


def show_settings() -> None:
    root = tk.Tk()
    root.title("VoiceBridge - Settings")
    root.geometry("480x620")
    root.attributes("-topmost", True)

    settings = load_settings()
    frame = ttk.Frame(root, padding=16)
    frame.pack(fill="both", expand=True)

    fields: dict[str, tk.StringVar | tk.BooleanVar] = {}

    def add_text(label: str, value: str, attr: str, secret: bool = False) -> None:
        ttk.Label(frame, text=label).pack(anchor="w", pady=(8, 2))
        var = tk.StringVar(value=value)
        entry = ttk.Entry(frame, textvariable=var, show="*" if secret else "")
        entry.pack(fill="x")
        fields[attr] = var

    def add_bool(label: str, value: bool, attr: str) -> None:
        var = tk.BooleanVar(value=value)
        ttk.Checkbutton(frame, text=label, variable=var).pack(anchor="w", pady=(6, 0))
        fields[attr] = var

    add_text("Target language code (en, hi, es, ...)", settings.target_language, "target_language")
    add_text(
        "Source language override (blank for auto)",
        settings.source_language_override or "",
        "source_language_override",
    )
    add_text("Hotkey", settings.hotkey, "hotkey")
    add_text(
        "Translation provider (argos, nllb, api)",
        settings.translation_provider,
        "translation_provider",
    )
    add_text("API endpoint (HTTPS, if provider=api)", settings.api_endpoint, "api_endpoint")
    add_text("API key (if provider=api)", settings.api_key, "api_key", secret=True)
    add_text("ASR model path (blank for default)", settings.asr_model_path, "asr_model_path")
    add_text("Silence timeout seconds (0.3-3.0)", str(settings.silence_seconds), "silence_seconds")
    add_bool("Auto-inject without preview", settings.auto_inject, "auto_inject")
    add_bool("Enable preview window", settings.preview_enabled, "preview_enabled")
    add_bool(
        "Allow Argos to download language packages",
        settings.argos_allow_download,
        "argos_allow_download",
    )

    def save() -> None:
        try:
            payload = {
                "target_language": fields["target_language"].get(),
                "source_language_override": fields["source_language_override"].get() or None,
                "hotkey": fields["hotkey"].get(),
                "translation_provider": fields["translation_provider"].get(),
                "api_endpoint": fields["api_endpoint"].get(),
                "api_key": fields["api_key"].get(),
                "asr_model_path": fields["asr_model_path"].get(),
                "auto_inject": fields["auto_inject"].get(),
                "preview_enabled": fields["preview_enabled"].get(),
                "argos_allow_download": fields["argos_allow_download"].get(),
                "silence_seconds": float(fields["silence_seconds"].get()),
            }
            new_settings = Settings(**{**settings.model_dump(), **payload})
            save_settings(new_settings)
            messagebox.showinfo("VoiceBridge", "Settings saved")
            root.destroy()
        except Exception as exc:
            messagebox.showerror("VoiceBridge", str(exc))

    buttons = ttk.Frame(frame)
    buttons.pack(fill="x", pady=(16, 0))
    ttk.Button(buttons, text="Save", command=save).pack(side="right")

    root.mainloop()
