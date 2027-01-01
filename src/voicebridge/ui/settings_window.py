import sys

from voicebridge.config import load_settings, save_settings
from voicebridge.languages import (
    ARGOS_LANGUAGES,
    WHISPER_LANGUAGES,
    language_label,
    normalize_favorites,
)
from voicebridge.platform.autostart import set_launch_at_login
from voicebridge.settings.schema import Settings
from voicebridge.ui.avatar import BUSINESS_FONT, RoundedButton, business_font


def show_settings() -> None:
    if sys.platform == "darwin":
        from voicebridge.ui.macos_ui import show_macos_settings

        show_macos_settings()
        return
    show_tk_settings()


def show_tk_settings(on_ready=None) -> None:
    import tkinter as tk
    from tkinter import messagebox, ttk

    root = tk.Tk()
    root.title("VoiceBridge Settings")
    root.geometry("560x760")
    root.attributes("-topmost", True)
    root.configure(bg="#111827")
    font = BUSINESS_FONT if sys.platform.startswith("win") else business_font(11)

    settings = load_settings()
    frame = tk.Frame(root, bg="#111827", padx=16, pady=16)
    frame.pack(fill="both", expand=True)

    def add_label(text: str, pady: tuple[int, int] = (4, 2)) -> None:
        tk.Label(frame, text=text, bg="#111827", fg="#e5e7eb", font=font, anchor="w").pack(
            fill="x", pady=pady
        )

    add_label("Output language")
    target_var = tk.StringVar(value=settings.target_language)
    target_box = ttk.Combobox(
        frame,
        textvariable=target_var,
        values=[f"{item.code}  {language_label(item.code)}" for item in ARGOS_LANGUAGES],
        state="readonly",
        font=font,
    )
    target_box.pack(fill="x")
    target_box.set(f"{settings.target_language}  {language_label(settings.target_language)}")

    add_label("Source language", pady=(10, 2))
    source_var = tk.StringVar(value=settings.source_language_override or "auto")
    source_values = ["auto  Auto-detect"] + [
        f"{item.code}  {language_label(item.code)}" for item in WHISPER_LANGUAGES
    ]
    source_box = ttk.Combobox(
        frame, textvariable=source_var, values=source_values, state="readonly", font=font
    )
    source_box.pack(fill="x")
    if settings.source_language_override:
        source_label = language_label(settings.source_language_override)
        source_box.set(f"{settings.source_language_override}  {source_label}")
    else:
        source_box.set("auto  Auto-detect")

    add_label("Favourite languages (comma-separated codes)", pady=(10, 2))
    favorites_var = tk.StringVar(value=",".join(settings.favorite_languages))
    tk.Entry(
        frame,
        textvariable=favorites_var,
        font=font,
        relief="flat",
        bd=0,
        bg="#ffffff",
        fg="#111827",
        insertbackground="#111827",
    ).pack(fill="x")

    add_label("Silence timeout seconds (0.3-3.0)", pady=(10, 2))
    silence_var = tk.StringVar(value=str(settings.silence_seconds))
    tk.Entry(
        frame,
        textvariable=silence_var,
        font=font,
        relief="flat",
        bd=0,
        bg="#ffffff",
        fg="#111827",
        insertbackground="#111827",
    ).pack(fill="x")

    add_label("Microphone", pady=(10, 2))
    devices = []
    try:
        from voicebridge.audio.device_manager import probe_devices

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
    ttk.Combobox(
        frame, textvariable=device_var, values=device_labels, state="readonly", font=font
    ).pack(fill="x")

    add_label("Speech recognition backend", pady=(10, 2))
    backend_var = tk.StringVar(value=settings.asr_backend)
    ttk.Combobox(
        frame,
        textvariable=backend_var,
        values=["auto", "whisper", "tinyasr"],
        state="readonly",
        font=font,
    ).pack(fill="x")

    add_label("Allowlisted apps (comma-separated)", pady=(10, 2))
    allow_var = tk.StringVar(value=", ".join(settings.focus_allowlist))
    tk.Entry(
        frame,
        textvariable=allow_var,
        font=font,
        relief="flat",
        bd=0,
        bg="#ffffff",
        fg="#111827",
        insertbackground="#111827",
    ).pack(fill="x")

    add_label("Hotkey", pady=(10, 2))
    hotkey_var = tk.StringVar(value=settings.hotkey)
    tk.Entry(
        frame,
        textvariable=hotkey_var,
        font=font,
        relief="flat",
        bd=0,
        bg="#ffffff",
        fg="#111827",
        insertbackground="#111827",
    ).pack(fill="x")

    preview_var = tk.BooleanVar(value=settings.preview_enabled and not settings.auto_inject)
    tk.Checkbutton(
        frame,
        text="Show preview before typing (off types directly)",
        variable=preview_var,
        bg="#111827",
        fg="#e5e7eb",
        selectcolor="#1f2937",
        activebackground="#111827",
        activeforeground="#e5e7eb",
        font=font,
        highlightthickness=0,
        bd=0,
    ).pack(anchor="w", pady=(10, 0))

    launch_var = tk.BooleanVar(value=settings.launch_at_login)
    tk.Checkbutton(
        frame,
        text="Launch at login",
        variable=launch_var,
        bg="#111827",
        fg="#e5e7eb",
        selectcolor="#1f2937",
        activebackground="#111827",
        activeforeground="#e5e7eb",
        font=font,
        highlightthickness=0,
        bd=0,
    ).pack(anchor="w", pady=(6, 0))

    download_var = tk.BooleanVar(value=settings.argos_allow_download)
    tk.Checkbutton(
        frame,
        text="Allow Argos to download language packages",
        variable=download_var,
        bg="#111827",
        fg="#e5e7eb",
        selectcolor="#1f2937",
        activebackground="#111827",
        activeforeground="#e5e7eb",
        font=font,
        highlightthickness=0,
        bd=0,
    ).pack(anchor="w", pady=(6, 0))

    enabled_var = tk.BooleanVar(value=settings.enabled)
    tk.Checkbutton(
        frame,
        text="Start with VoiceBridge On",
        variable=enabled_var,
        bg="#111827",
        fg="#e5e7eb",
        selectcolor="#1f2937",
        activebackground="#111827",
        activeforeground="#e5e7eb",
        font=font,
        highlightthickness=0,
        bd=0,
    ).pack(anchor="w", pady=(6, 0))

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

    buttons = tk.Frame(frame, bg="#111827")
    buttons.pack(fill="x", pady=(16, 0))
    save_button = RoundedButton(
        buttons,
        text="Save",
        command=save,
        width=160,
        canvas_bg="#111827",
    )
    save_button.pack(side="right")
    if on_ready is not None:
        on_ready(root, save)
        return
    root.mainloop()
