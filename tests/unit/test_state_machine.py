import pytest

from voicebridge.core.state_machine import State, StateMachine


def test_initial_state_is_idle():
    sm = StateMachine()
    assert sm.state is State.IDLE


def test_valid_transition():
    sm = StateMachine()
    sm.transition(State.LISTENING)
    assert sm.state is State.LISTENING


def test_illegal_transition_raises():
    sm = StateMachine()
    with pytest.raises(ValueError):
        sm.transition(State.INJECTING)


def test_on_change_listener_fires():
    sm = StateMachine()
    changes = []
    sm.on_change(lambda prev, next_: changes.append((prev, next_)))
    sm.transition(State.LISTENING)
    assert changes == [(State.IDLE, State.LISTENING)]


def test_full_happy_path():
    sm = StateMachine()
    for target in [
        State.LISTENING,
        State.TRANSCRIBING,
        State.TRANSLATING,
        State.PREVIEW,
        State.INJECTING,
        State.IDLE,
    ]:
        sm.transition(target)
    assert sm.state is State.IDLE
