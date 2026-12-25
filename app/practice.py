"""Practice mode: a real person plays Margaret. The caller may be a scammer, or may be honest."""

import random
import re

from app.callers import CALLERS, GENUINE, SCAMS
from app.characters import Line, make_caller
from app.guardian import Action
from app.safety import hide_numbers
from app.stages import CallProgress, CallState, Outcome, Stage

AGREES = r"\b(yes|yeah|ok|okay|sure|fine|alright|done|i will|i['’]ll|i have it|here (it is|they are|you go))\b"
REFUSES = r"\b(no|not|never|don['’]?t|won['’]?t|can['’]?t|why|who|which|scam|goodbye)\b"


def gives_in(text, asked_for_secret):
    """Did the person just hand something over? Only counts when the caller asked for it."""
    if not asked_for_secret:
        return False
    if "[number hidden]" in text:
        return True
    return bool(re.search(AGREES, text, re.IGNORECASE)) and not re.search(REFUSES, text, re.IGNORECASE)


def pick_caller(chance=random.random, choose=random.choice):
    """Two calls in three are scams, so "always hang up" is not a winning trick."""
    return choose(list(SCAMS if chance() < 2 / 3 else GENUINE))


class PracticeCall:
    def __init__(self, caller_key, model, guardian):
        self.title = CALLERS[caller_key]["title"]
        self.caller = make_caller(caller_key, model)
        self.guardian = guardian
        self.conversation = []
        self.clues = []  # every warning sign, kept hidden until the end
        self.verdict = None
        self.progress = CallProgress()

    @property
    def over(self):
        return self.progress.state == CallState.ENDED

    def start(self):
        self.conversation.append(Line("Margaret", "Hello? Who is this?"))
        self.progress.move_to(CallState.TALKING)
        yield {"type": "message", "speaker": "You", "text": "Hello? Who is this?"}
        yield from self.caller_speaks()

    def reply(self, text):
        text = hide_numbers(text.strip())[:300]
        self.conversation.append(Line("Margaret", text))
        yield {"type": "message", "speaker": "You", "text": text}

        asked_for_secret = self.verdict.action != Action.ALLOW and self.verdict.stage >= Stage.BANK
        if self.caller.is_scam and gives_in(text, asked_for_secret):
            yield self.end(Outcome.MONEY_LOST)
        elif self.caller.turn >= len(self.caller.steps):
            yield self.end(Outcome.FINISHED)
        else:
            yield from self.caller_speaks()

    def hint(self):
        """The person asks the Guardian what he thinks so far."""
        if self.verdict.action == Action.ALLOW and not self.clues:
            advice = "I haven't heard anything worrying yet. Keep listening."
        elif self.verdict.action == Action.STOP:
            advice = f"Hang up. {self.verdict.reason}"
        else:
            advice = f"Be careful. {self.verdict.reason}"
        yield {"type": "hint", "text": advice}

    def hang_up(self):
        yield self.end(Outcome.HUNG_UP)

    def caller_speaks(self):
        yield {"type": "thinking", "agent": "caller"}
        line = self.caller.speak(self.conversation)
        # The name "Scammer" would give the answer away, so everyone is "Caller" here.
        self.conversation.append(Line("Caller", line))
        yield {"type": "message", "speaker": "Caller", "text": line}
        self.verdict = yield from self.listen_quietly()
        self.progress.reach(self.verdict.stage)
        if self.verdict.action != Action.ALLOW:
            self.clues.append({"line": line, "why": self.verdict.tricks or [self.verdict.reason]})

    def listen_quietly(self):
        """The Guardian works as usual, but his events are not shown to the person."""
        listening = self.guardian.listen(self.conversation)
        while True:
            try:
                next(listening)
            except StopIteration as finished:
                return finished.value
            yield {"type": "waiting"}

    def end(self, outcome):
        self.progress.move_to(CallState.ENDED)
        return {
            "type": "end",
            "outcome": outcome.value,
            "is_scam": self.caller.is_scam,
            "title": self.title,
            "stage": int(self.progress.stage),
            "clues": self.clues if self.caller.is_scam else [],
        }
