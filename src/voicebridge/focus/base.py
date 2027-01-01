from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class FocusTarget:
    editable: bool = False
    secure: bool = False
    app_name: str = ""
    window_title: str = ""
    role: str = ""
    element_id: str = ""
    has_insertion_point: bool = False
    allowlisted: bool = False
    pid: int = 0

    def identity(self) -> str:
        return "|".join(
            (
                self.app_name.strip().lower(),
                str(self.pid),
                self.element_id,
                self.role,
                self.window_title.strip().lower(),
            )
        )

    def same_target(self, other: "FocusTarget") -> bool:
        if self.secure or other.secure:
            return False
        if self.pid and other.pid and self.pid != other.pid:
            return False
        if (
            self.app_name
            and other.app_name
            and self.app_name.strip().lower() != other.app_name.strip().lower()
        ):
            return False
        if self.element_id and other.element_id:
            return self.element_id == other.element_id
        return self.identity() == other.identity()


class FocusDetector(ABC):
    @abstractmethod
    def snapshot(self) -> FocusTarget: ...
