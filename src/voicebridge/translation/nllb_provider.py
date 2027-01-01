import threading
from typing import Any

from voicebridge.logging_setup import get_logger
from voicebridge.translation.base import TranslationProvider

log = get_logger(__name__)


class NLLBProvider(TranslationProvider):
    def __init__(self, model_name: str = "facebook/nllb-200-distilled-600M") -> None:
        self.model_name = model_name
        self._tokenizer: Any = None
        self._model: Any = None
        self._lock = threading.Lock()

    def _ensure(self) -> None:
        if self._model is not None:
            return
        try:
            from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
        except ImportError as exc:
            raise RuntimeError("transformers not installed") from exc
        self._tokenizer = AutoTokenizer.from_pretrained(self.model_name)
        self._model = AutoModelForSeq2SeqLM.from_pretrained(self.model_name)
        log.info("nllb_model_loaded", model=self.model_name)

    def translate(self, text: str, source_language: str, target_language: str) -> str:
        with self._lock:
            self._ensure()
            src = self._map_language(source_language)
            tgt = self._map_language(target_language)
            self._tokenizer.src_lang = src
            encoded = self._tokenizer(text, return_tensors="pt")
            generated = self._model.generate(
                **encoded,
                forced_bos_token_id=self._tokenizer.convert_tokens_to_ids(tgt),
            )
            decoded = self._tokenizer.batch_decode(generated, skip_special_tokens=True)[0]
        from voicebridge.translation.quality import sanitize_translation

        return sanitize_translation(text, decoded)

    def _map_language(self, code: str) -> str:
        mapping = {
            "en": "eng_Latn",
            "hi": "hin_Deva",
            "es": "spa_Latn",
            "fr": "fra_Latn",
            "de": "deu_Latn",
            "zh": "zho_Hans",
            "ja": "jpn_Jpan",
            "ko": "kor_Hang",
            "ar": "arb_Arab",
            "ru": "rus_Cyrl",
            "pt": "por_Latn",
        }
        return mapping.get(code, code)
