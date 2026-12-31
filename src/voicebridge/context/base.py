from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional


@dataclass
class Context:
    window_title: str = ""
    app_name: str = ""
    selected_text: str = ""
    clipboard_text: str = ""


class ContextProvider(ABC):
    @abstractmethod
    def current(self) -> Context:
        ...
