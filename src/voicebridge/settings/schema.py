
from pydantic import BaseModel, field_validator


class Settings(BaseModel):
    schema_version: int = 1
    target_language: str = "en"
    source_language_override: str | None = None
    hotkey: str = "<ctrl>+<alt>+space"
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
        if isinstance(value, str) and value.strip() in {"++space", "+space", ""}:
            return "<ctrl>+<alt>+space"
        return value

    class Config:
        extra = "ignore"
        validate_assignment = True
