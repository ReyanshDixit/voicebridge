from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any


class EventType(str, Enum):
    TRIGGER = "trigger"
    AUDIO_STARTED = "audio_started"
    AUDIO_STOPPED = "audio_stopped"
    TRANSCRIPT_READY = "transcript_ready"
    LANGUAGE_DETECTED = "language_detected"
    TRANSLATION_READY = "translation_ready"
    PREVIEW_CONFIRMED = "preview_confirmed"
    INJECTION_DONE = "injection_done"
    ERROR = "error"
    CANCEL = "cancel"


@dataclass
class Event:
    type: EventType
    payload: dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.utcnow)
    correlation_id: str = ""
