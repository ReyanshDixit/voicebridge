import time
from collections.abc import Callable
from urllib.parse import urlparse

import httpx

from voicebridge.logging_setup import get_logger
from voicebridge.translation.base import TranslationProvider

log = get_logger(__name__)


def require_https_endpoint(endpoint: str) -> str:
    parsed = urlparse(endpoint)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ValueError("translation API endpoint must use HTTPS")
    return endpoint


class APIProvider(TranslationProvider):
    def __init__(
        self,
        endpoint: str,
        api_key: str | None = None,
        timeout: float = 10.0,
        max_attempts: int = 3,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.endpoint = require_https_endpoint(endpoint)
        self.api_key = api_key
        self.timeout = timeout
        self.max_attempts = max(1, min(max_attempts, 3))
        self.transport = transport
        self.sleep = sleep

    def translate(self, text: str, source_language: str, target_language: str) -> str:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        payload = {
            "q": text,
            "source": source_language,
            "target": target_language,
            "format": "text",
        }
        transport = self.transport or httpx.HTTPTransport(retries=3)
        last_error: Exception | None = None
        for attempt in range(self.max_attempts):
            try:
                with httpx.Client(timeout=self.timeout, transport=transport) as client:
                    response = client.post(self.endpoint, json=payload, headers=headers)
                    response.raise_for_status()
                    data = response.json()
                translated = str(data.get("translatedText", ""))
                from voicebridge.translation.quality import sanitize_translation

                return sanitize_translation(text, translated)
            except (httpx.HTTPError, ValueError) as exc:
                last_error = exc
                log.warning(
                    "api_translate_retry",
                    attempt=attempt + 1,
                    max_attempts=self.max_attempts,
                    error=str(exc),
                )
                if attempt + 1 < self.max_attempts:
                    self.sleep(0.1 * (2**attempt))
        raise RuntimeError("translation API failed after retries") from last_error
