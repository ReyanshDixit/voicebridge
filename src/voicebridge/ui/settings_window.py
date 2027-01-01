from voicebridge.audio.device_manager import probe_devices
from voicebridge.config import load_settings, save_settings
from voicebridge.languages import (
    ARGOS_LANGUAGES,
    WHISPER_LANGUAGES,
    language_label,
    normalize_favorites,
)
from voicebridge.platform.autostart import set_launch_at_login
from voicebridge.settings.schema import Settings


def show_settings() -> None:
    import sys

    if sys.platform == "darwin":
        from voicebridge.ui.macos_ui import show_macos_settings

        show_macos_settings()
        return
    show_tk_settings()


def show_tk_settings() -> None:
    import tkinter as tk
    from tkinter import messagebox, ttk

    root = tk.Tk()
    root.title("VoiceBridge Settings")
    root.geometry("560x720")
    root.attributes("-topmost", True)

    settings = load_settings()
    frame = ttk.Frame(root, padding=16)
    frame.pack(fill="both", expand=True)

    ttk.Label(frame, text="Output language").pack(anchor="w", pady=(4, 2))
    target_var = tk.StringVar(value=settings.target_language)
    target_box = ttk.Combobox(
        frame,
        textvariable=target_var,
        values=[f"{item.code}  {language_label(item.code)}" for item in ARGOS_LANGUAGES],
        state="readonly",
    )
    target_box.pack(fill="x")
    target_box.set(f"{settings.target_language}  {language_label(settings.target_language)}")

    ttk.Label(frame, text="Source language").pack(anchor="w", pady=(10, 2))
    source_var = tk.StringVar(value=settings.source_language_override or "auto")
    source_values = ["auto  Auto-detect"] + [
        f"{item.code}  {language_label(item.code)}" for item in WHISPER_LANGUAGES
    ]
    source_box = ttk.Combobox(
        frame, textvariable=source_var, values=source_values, state="readonly"
    )
    source_box.pack(fill="x")
    if settings.source_language_override:
        source_label = language_label(settings.source_language_override)
        source_box.set(f"{settings.source_language_override}  {source_label}")
    else:
        source_box.set("auto  Auto-detect")

    ttk.Label(frame, text="Favourite languages (comma-separated codes)").pack(
        anchor="w", pady=(10, 2)
    )
    favorites_var = tk.StringVar(value=",".join(settings.favorite_languages))
    ttk.Entry(frame, textvariable=favorites_var).pack(fill="x")

    ttk.Label(frame, text="Silence timeout seconds (0.3-3.0)").pack(anchor="w", pady=(10, 2))
    silence_var = tk.StringVar(value=str(settings.silence_seconds))
    ttk.Entry(frame, textvariable=silence_var).pack(fill="x")

    ttk.Label(frame, text="Microphone").pack(anchor="w", pady=(10, 2))
    devices = []
    try:
        devices = probe_devices()
    except Exception:
        devices = []
    device_labels = ["default"] + [f"{item['index']}: {item['name']}" for item in devices]
    device_var = tk.StringVar(value="default")
    if settings.audio_device is not None:
        for item in devices:
            if item["index"] == settings.audio_device:
                device_var.set(f"{item['index']}: {item['name']}")
                break
    ttk.Combobox(frame, textvariable=device_var, values=device_labels, state="readonly").pack(
        fill="x"
    )

    ttk.Label(frame, text="Speech recognition backend").pack(anchor="w", pady=(10, 2))
    backend_var = tk.StringVar(value=settings.asr_backend)
    ttk.Combobox(
        frame,
        textvariable=backend_var,
        values=["auto", "whisper", "tinyasr"],
        state="readonly",
    ).pack(fill="x")

    ttk.Label(frame, text="Allowlisted apps (comma-separated)").pack(anchor="w", pady=(10, 2))
    allow_var = tk.StringVar(value=", ".join(settings.focus_allowlist))
    ttk.Entry(frame, textvariable=allow_var).pack(fill="x")

    ttk.Label(frame, text="Hotkey").pack(anchor="w", pady=(10, 2))
    hotkey_var = tk.StringVar(value=settings.hotkey)
    ttk.Entry(frame, textvariable=hotkey_var).pack(fill="x")

    preview_var = tk.BooleanVar(value=settings.preview_enabled and not settings.auto_inject)
    ttk.Checkbutton(
        frame,
        text="Show preview before typing (off types directly)",
        variable=preview_var,
    ).pack(anchor="w", pady=(10, 0))

    launch_var = tk.BooleanVar(value=settings.launch_at_login)
    ttk.Checkbutton(frame, text="Launch at login", variable=launch_var).pack(
        anchor="w", pady=(6, 0)
    )

    download_var = tk.BooleanVar(value=settings.argos_allow_download)
    ttk.Checkbutton(
        frame,
        text="Allow Argos to download language packages",
        variable=download_var,
    ).pack(anchor="w", pady=(6, 0))

    enabled_var = tk.BooleanVar(value=settings.enabled)
    ttk.Checkbutton(frame, text="Start with VoiceBridge On", variable=enabled_var).pack(
        anchor="w", pady=(6, 0)
    )

    def _code_from_combo(raw: str) -> str:
        return raw.split()[0].strip().lower()

    def save() -> None:
        try:
            preview = bool(preview_var.get())
            device_raw = device_var.get()
            audio_device = None
            if device_raw and device_raw != "default":
                audio_device = int(device_raw.split(":", 1)[0])
            source_code = _code_from_combo(source_box.get())
            payload = {
                "target_language": _code_from_combo(target_box.get()),
                "source_language_override": None if source_code == "auto" else source_code,
                "favorite_languages": normalize_favorites(
                    [part.strip() for part in favorites_var.get().split(",")]
                ),
                "silence_seconds": float(silence_var.get()),
                "audio_device": audio_device,
                "asr_backend": backend_var.get(),
                "focus_allowlist": [
                    part.strip() for part in allow_var.get().split(",") if part.strip()
                ],
                "hotkey": hotkey_var.get(),
                "preview_enabled": preview,
                "auto_inject": not preview,
                "launch_at_login": bool(launch_var.get()),
                "argos_allow_download": bool(download_var.get()),
                "enabled": bool(enabled_var.get()),
            }
            new_settings = Settings(**{**settings.model_dump(), **payload})
            save_settings(new_settings)
            set_launch_at_login(new_settings.launch_at_login)
            messagebox.showinfo("VoiceBridge", "Settings saved")
            root.destroy()
        except Exception as exc:
            messagebox.showerror("VoiceBridge", str(exc))

    buttons = ttk.Frame(frame)
    buttons.pack(fill="x", pady=(16, 0))
    ttk.Button(buttons, text="Save", command=save).pack(side="right")
    root.mainloop()
