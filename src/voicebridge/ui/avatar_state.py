from enum import Enum


class AvatarState(str, Enum):
    OFF = "off"
    ON_IDLE = "on_idle"
    LISTENING = "listening"
    TRANSLATING = "translating"
    ERROR = "error"


def avatar_state_from_runtime(
    enabled: bool,
    pipeline_state: str,
    error: bool = False,
) -> AvatarState:
    if error or pipeline_state == "error":
        return AvatarState.ERROR
    if not enabled:
        return AvatarState.OFF
    if pipeline_state in {"listening", "transcribing"}:
        return AvatarState.LISTENING
    if pipeline_state in {"translating", "preview", "injecting"}:
        return AvatarState.TRANSLATING
    return AvatarState.ON_IDLE


DOT_COUNTS = {
    AvatarState.OFF: 5,
    AvatarState.ON_IDLE: 5,
    AvatarState.LISTENING: 5,
    AvatarState.TRANSLATING: 5,
    AvatarState.ERROR: 5,
}


def dot_style(state: AvatarState, index: int, tick: int) -> tuple[int, str]:
    phase = (tick + index * 3) % 20
    if state is AvatarState.OFF:
        radius = 4
        color = "#6b7280"
    elif state is AvatarState.ON_IDLE:
        radius = 5 + (1 if phase < 10 else 0)
        color = "#e5e7eb"
    elif state is AvatarState.LISTENING:
        radius = 4 + (phase % 6)
        color = "#60a5fa"
    elif state is AvatarState.TRANSLATING:
        radius = 5 + ((phase + index) % 4)
        color = "#a78bfa"
    else:
        radius = 5 + (2 if tick % 8 < 4 else 0)
        color = "#f87171"
    return radius, color
