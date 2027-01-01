import logging
import logging.handlers
import re
import sys
from pathlib import Path

import structlog
from platformdirs import user_log_dir

REDACT_KEYS = {
    "text",
    "transcript",
    "source_text",
    "translated_text",
    "partial",
    "preview",
    "clipboard",
    "api_key",
    "password",
}
REDACT_PATTERN = re.compile(
    r"(source_text|translated_text|transcript|partial|api_key|password)=([^\s]+)",
    re.IGNORECASE,
)


def redact_event_dict(logger, method_name, event_dict):
    redacted = {}
    for key, value in event_dict.items():
        if str(key).lower() in REDACT_KEYS:
            redacted[key] = "[redacted]"
        elif isinstance(value, str):
            redacted[key] = REDACT_PATTERN.sub(r"\1=[redacted]", value)
        else:
            redacted[key] = value
    if "event" in redacted and isinstance(redacted["event"], str):
        redacted["event"] = REDACT_PATTERN.sub(r"\1=[redacted]", redacted["event"])
    return redacted


def default_log_file() -> Path:
    if sys.platform == "darwin":
        directory = Path.home() / "Library" / "Logs" / "VoiceBridge"
    else:
        directory = Path(user_log_dir("voicebridge"))
    directory.mkdir(parents=True, exist_ok=True)
    return directory / "voicebridge.log"


def configure_logging(level: str = "INFO", log_file: Path | None = None) -> None:
    numeric = getattr(logging, level.upper(), logging.INFO)
    formatter = structlog.stdlib.ProcessorFormatter(
        processor=structlog.dev.ConsoleRenderer(),
        foreign_pre_chain=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
        ],
    )
    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    file_handler = logging.handlers.RotatingFileHandler(
        log_file or default_log_file(),
        maxBytes=5_000_000,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(stream_handler)
    root.addHandler(file_handler)
    root.setLevel(numeric)
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            redact_event_dict,
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        wrapper_class=structlog.make_filtering_bound_logger(numeric),
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str) -> structlog.BoundLogger:
    return structlog.get_logger(name)
