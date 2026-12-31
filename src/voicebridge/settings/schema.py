from typing import Optional

from pydantic import BaseModel, Field


class Settings(BaseModel):
    schema_version: int = 1
    target_language: str = "en"
    source_language_override: Optional[str] = None
    hotkey: str = "<ctrl>+<alt>+space"
    translation_provider: str = "argos"
    api_endpoint: str = ""
    api_key: str = ""
    asr_model_path: str = ""
    audio_device: Optional[int] = None
    auto_inject: bool = False
    preview_enabled: bool = True
    log_level: str = "INFO"
    theme: str = "system"

    class Config:
        extra = "ignore"
        validate_assignment = True
