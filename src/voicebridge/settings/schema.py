from pydantic import BaseModel, field_validator

_PYNPUT_KEY_NAMES = frozenset(
    {
        "alt",
        "alt_gr",
        "alt_l",
        "alt_r",
        "backspace",
        "caps_lock",
        "cmd",
        "cmd_l",
        "cmd_r",
        "ctrl",
        "ctrl_l",
        "ctrl_r",
        "delete",
        "down",
        "end",
        "enter",
        "esc",
        "home",
        "insert",
        "left",
        "media_next",
        "media_play_pause",
        "media_previous",
        "media_volume_down",
        "media_volume_mute",
        "media_volume_up",
        "menu",
        "num_lock",
        "page_down",
        "page_up",
        "pause",
        "print_screen",
        "right",
        "scroll_lock",
        "shift",
        "shift_l",
        "shift_r",
        "space",
        "tab",
        "up",
        *(f"f{index}" for index in range(1, 21)),
    }
)


def _canonical_hotkey_token(token: str) -> str | None:
    if len(token) == 1:
        return token.lower()
    if len(token) > 2 and token.startswith("<") and token.endswith(">"):
        name = token[1:-1].lower()
        if name in _PYNPUT_KEY_NAMES:
            return f"<{name}>"
    return None


class Settings(BaseModel):
    schema_version: int = 1
    target_language: str = "en"
    source_language_override: str | None = None
    hotkey: str = "<ctrl>+<alt>+<space>"
    translation_provider: str = "argos"
    api_endpoint: str = ""
    api_key: str = ""
    asr_model_path: str = ""
    audio_device: int | None = None
    auto_inject: bool = False
    preview_enabled: bool = True
    log_level: str = "INFO"
    theme: str = "system"

    @field_validator("hotkey", mode="before")
    @classmethod
    def migrate_hotkey(cls, value: object) -> object:
        if isinstance(value, str) and ("++" in value or value.strip() in {"space", ""}):
            return "<ctrl>+<alt>+<space>"
        return value

    @field_validator("hotkey")
    @classmethod
    def validate_hotkey(cls, value: str) -> str:
        seen: set[str] = set()
        for token in value.split("+"):
            canonical = _canonical_hotkey_token(token)
            if canonical is None:
                raise ValueError(
                    f"invalid hotkey {value!r}: token {token!r} must be a single "
                    "character or a known <key> name"
                )
            if canonical in seen:
                raise ValueError(f"invalid hotkey {value!r}: duplicate token {token!r}")
            seen.add(canonical)
        return value

    class Config:
        extra = "ignore"
        validate_assignment = True
