from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, field_validator

from voicebridge.languages import (
    DEFAULT_FAVORITES,
    is_known_output_language,
    is_known_source_language,
    normalize_favorites,
)


class Settings(BaseModel):
    model_config = ConfigDict(extra="ignore", validate_assignment=True)

    schema_version: int = 2
    enabled: bool = False
    target_language: str = "en"
    source_language_override: str | None = None
    source_languages: list[str] = []
    favorite_languages: list[str] = list(DEFAULT_FAVORITES)
    hotkey: str = "<ctrl>+<alt>+<space>"
    translation_provider: str = "argos"
    api_endpoint: str = ""
    api_key: str = ""
    asr_model_path: str = ""
    asr_backend: str = "auto"
    audio_device: int | None = None
    auto_inject: bool = True
    preview_enabled: bool = False
    argos_allow_download: bool = False
    silence_seconds: float = 0.65
    log_level: str = "INFO"
    theme: str = "system"
    launch_at_login: bool = False
    focus_allowlist: list[str] = [
        "Telegram",
        "Telegram Desktop",
        "org.telegram.desktop",
        "Telegram.exe",
    ]
    avatar_x: int | None = None
    avatar_y: int | None = None
    focus_poll_ms: int = 200

    @field_validator("hotkey", mode="before")
    @classmethod
    def migrate_hotkey(cls, value: object) -> object:
        if isinstance(value, str) and ("++" in value or value.strip() in {"space", ""}):
            return "<ctrl>+<alt>+<space>"
        return value

    @field_validator("hotkey")
    @classmethod
    def validate_hotkey(cls, value: str) -> str:
        tokens = value.split("+")
        for token in tokens:
            if not token:
                raise ValueError(f"malformed hotkey token in {value!r}")
            if token.startswith("<") or token.endswith(">"):
                if not (token.startswith("<") and token.endswith(">") and len(token) > 2):
                    raise ValueError(f"malformed hotkey token {token!r} in {value!r}")
            elif len(token) > 1:
                raise ValueError(
                    f"malformed hotkey token {token!r} in {value!r}; wrap special keys in <>"
                )
        return value

    @field_validator("silence_seconds")
    @classmethod
    def validate_silence_seconds(cls, value: float) -> float:
        seconds = float(value)
        if seconds < 0.3 or seconds > 3.0:
            raise ValueError("silence_seconds must be between 0.3 and 3.0")
        return seconds

    @field_validator("api_endpoint")
    @classmethod
    def validate_api_endpoint(cls, value: str) -> str:
        if not value:
            return value
        parsed = urlparse(value)
        if parsed.scheme != "https" or not parsed.netloc:
            raise ValueError("translation API endpoint must use HTTPS")
        return value

    @field_validator("target_language")
    @classmethod
    def validate_target_language(cls, value: str) -> str:
        code = (value or "en").strip().lower()
        if not is_known_output_language(code):
            raise ValueError(f"unsupported target language {value!r}")
        return code

    @field_validator("source_language_override")
    @classmethod
    def validate_source_language(cls, value: str | None) -> str | None:
        if value is None:
            return None
        code = str(value).strip().lower()
        if not code or code in {"auto", "detect"}:
            return None
        if not is_known_source_language(code):
            raise ValueError(f"unsupported source language {value!r}")
        return code

    @field_validator("source_languages")
    @classmethod
    def validate_source_languages(cls, value: list[str]) -> list[str]:
        cleaned: list[str] = []
        for item in value:
            code = str(item).strip().lower()
            if not code or code in {"auto", "detect"}:
                continue
            if not is_known_source_language(code):
                raise ValueError(f"unsupported source language {item!r}")
            if code not in cleaned:
                cleaned.append(code)
        return cleaned

    def constrained_source_languages(self) -> tuple[str, ...]:
        if self.source_language_override:
            return (self.source_language_override,)
        return tuple(self.source_languages)

    @field_validator("favorite_languages")
    @classmethod
    def validate_favorites(cls, value: list[str]) -> list[str]:
        return normalize_favorites(value)

    @field_validator("asr_backend")
    @classmethod
    def validate_asr_backend(cls, value: str) -> str:
        backend = (value or "auto").strip().lower()
        if backend not in {"auto", "tinyasr", "whisper"}:
            raise ValueError("asr_backend must be auto, tinyasr, or whisper")
        return backend

    @field_validator("focus_poll_ms")
    @classmethod
    def validate_focus_poll_ms(cls, value: int) -> int:
        poll = int(value)
        if poll < 150 or poll > 250:
            raise ValueError("focus_poll_ms must be between 150 and 250")
        return poll

    @field_validator("focus_allowlist")
    @classmethod
    def validate_allowlist(cls, value: list[str]) -> list[str]:
        cleaned: list[str] = []
        for item in value:
            name = str(item).strip()
            if name and name not in cleaned:
                cleaned.append(name)
        return cleaned
