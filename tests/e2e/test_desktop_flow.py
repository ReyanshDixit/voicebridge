from voicebridge.core.pipeline import Pipeline
from voicebridge.core.state_machine import State, StateMachine


def test_end_to_end_state_flow():
    sm = StateMachine()
    sm.transition(State.LISTENING)
    sm.transition(State.TRANSCRIBING)
    sm.transition(State.TRANSLATING)
    sm.transition(State.PREVIEW)
    sm.transition(State.INJECTING)
    sm.transition(State.IDLE)
    assert sm.state is State.IDLE


def test_error_recovery_flow():
    sm = StateMachine()
    sm.transition(State.LISTENING)
    sm.transition(State.ERROR)
    sm.transition(State.IDLE)
    assert sm.state is State.IDLE
