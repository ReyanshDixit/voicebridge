from abc import ABC, abstractmethod

from voicebridge.context.base import Context


class TextInjector(ABC):
    @abstractmethod
    def inject(self, text: str, context: Context) -> None:
        ...
