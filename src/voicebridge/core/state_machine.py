from collections.abc import Callable
from enum import Enum


class State(str, Enum):
    IDLE = "idle"
    LISTENING = "listening"
    TRANSCRIBING = "transcribing"
    TRANSLATING = "translating"
    PREVIEW = "preview"
    INJECTING = "injecting"
    ERROR = "error"


TRANSITIONS: dict[State, set[State]] = {
    State.IDLE: {State.LISTENING, State.ERROR},
    State.LISTENING: {State.TRANSCRIBING, State.IDLE, State.ERROR},
    State.TRANSCRIBING: {
        State.TRANSLATING,
        State.PREVIEW,
        State.INJECTING,
        State.IDLE,
        State.ERROR,
    },
    State.TRANSLATING: {State.PREVIEW, State.INJECTING, State.IDLE, State.ERROR},
    State.PREVIEW: {State.INJECTING, State.IDLE, State.ERROR},
    State.INJECTING: {State.IDLE, State.ERROR},
    State.ERROR: {State.IDLE},
}


class StateMachine:
    def __init__(self) -> None:
        self._state = State.IDLE
        self._listeners: list[Callable[[State, State], None]] = []

    @property
    def state(self) -> State:
        return self._state

    def can_transition(self, target: State) -> bool:
        return target in TRANSITIONS.get(self._state, set())

    def transition(self, target: State) -> None:
        if not self.can_transition(target):
            raise ValueError(f"illegal transition {self._state} -> {target}")
        previous = self._state
        self._state = target
        for listener in self._listeners:
            listener(previous, target)

    def on_change(self, listener: Callable[[State, State], None]) -> None:
        self._listeners.append(listener)

    def reset(self) -> None:
        self._state = State.IDLE
