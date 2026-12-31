from abc import ABC, abstractmethod


class TranslationProvider(ABC):
    @abstractmethod
    def translate(self, text: str, source_language: str, target_language: str) -> str:
        ...

    def supports_language(self, language: str) -> bool:
        return True
