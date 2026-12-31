from typing import Optional

import httpx

from voicebridge.logging_setup import get_logger
from voicebridge.translation.base import TranslationProvider


log = get_logger(__name__)


class APIProvider(TranslationProvider):
    def __init__(
        self,
        endpoint: str,
        api_key: Optional[str] = None,
        timeout: float = 10.0,
    ) -> None:
        self.endpoint = endpoint
        self.api_key = api_key
        self.timeout = timeout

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
        with httpx.Client(timeout=self.timeout) as client:
            response = client.post(self.endpoint, json=payload, headers=headers)
            response.raise_for_status()
            data = response.json()
        return data.get("translatedText", "")
