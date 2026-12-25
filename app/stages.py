"""Where the call is, and how far the scam has gone. This is the project's state machine."""

from enum import Enum, IntEnum


class Stage(IntEnum):
    """The steps of a phone scam. A bigger number means more danger."""

    HELLO = 0  # normal talk
    FEAR = 1  # "something terrible has happened"
    ACCESS = 2  # "let me into your computer"
    BANK = 3  # "open your bank", "read me the code"
    PAYMENT = 4  # "send the money"


class CallState(str, Enum):
    RINGING = "ringing"
    TALKING = "talking"
    DECOY = "decoy"
    ENDED = "ended"


class Outcome(str, Enum):
    SAVED = "saved"  # the Guardian stopped a scam
    FALSE_ALARM = "false_alarm"  # the Guardian stopped a genuine call
    HUNG_UP = "hung_up"  # she put the phone down herself
    MONEY_LOST = "money_lost"  # she handed over money or a secret
    FINISHED = "finished"  # the call ran its full length
    LEFT = "left"  # the person watching closed the page
    ERROR = "error"  # the AI stopped working


# From each state, the only states the call may move to next.
ALLOWED = {
    CallState.RINGING: {CallState.TALKING, CallState.ENDED},
    CallState.TALKING: {CallState.DECOY, CallState.ENDED},
    CallState.DECOY: {CallState.ENDED},
    CallState.ENDED: set(),
}


class CallProgress:
    def __init__(self):
        self.state = CallState.RINGING
        self.stage = Stage.HELLO

    def move_to(self, new_state):
        if new_state not in ALLOWED[self.state]:
            raise ValueError(f"A call can't go from {self.state.value} to {new_state.value}")
        self.state = new_state

    def reach(self, stage):
        # The danger only ever goes up. A scammer who turns friendly again is still a scammer.
        self.stage = max(self.stage, stage)
