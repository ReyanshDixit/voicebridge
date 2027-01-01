from urllib.parse import urlparse

from pydantic import BaseModel, field_validator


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
    argos_allow_download: bool = False
    silence_seconds: float = 0.65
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

    class Config:
        extra = "ignore"
        validate_assignment = True
