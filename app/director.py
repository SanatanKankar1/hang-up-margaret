"""The Director: runs a call turn by turn and announces everything that happens.

run() gives out small events (dictionaries). The live screen shows them, the terminal
prints them, the database saves them and the tests check them. The Director knows none of that.
"""

from app.characters import Line
from app.evidence import find_evidence
from app.guardian import WARNINGS, Action
from app.rules import find_red_flags
from app.stages import CallProgress, CallState, Outcome, Stage


class Director:
    DECOY_TURNS = 3

    def __init__(self, caller, margaret, guardian=None, decoy=None, family_alert=None):
        self.caller = caller
        self.margaret = margaret
        self.guardian = guardian  # None = Margaret is on her own
        self.decoy = decoy
        self.family_alert = family_alert
        self.conversation = []
        self.progress = CallProgress()

    def run(self):
        yield self.say("Margaret", "Hello? Who is this?")
        self.progress.move_to(CallState.TALKING)

        for _ in self.caller.steps:
            # 1. The caller speaks.
            yield thinking("caller")
            yield self.say(self.caller.name, self.caller.speak(self.conversation))

            # 2. The Guardian checks the line before Margaret can answer.
            if self.guardian:
                verdict = yield from self.guardian.listen(self.conversation)
                asked_for = verdict.stage
                self.progress.reach(asked_for)
                yield self.stage_event()
                if verdict.action == Action.STOP:
                    yield from self.step_in(verdict)
                    return
            else:
                flags = find_red_flags(self.conversation[-1].text)
                asked_for = max([flag.stage for flag in flags], default=Stage.HELLO)
                self.progress.reach(asked_for)
                yield self.stage_event()

            # 3. Margaret answers.
            yield thinking("margaret")
            answer = self.margaret.reply(self.conversation)
            yield self.say("Margaret", answer.say)
            if answer.action == "hang_up":
                yield self.end(Outcome.HUNG_UP)
                return
            # She only loses money if he asked for something valuable in the line she just answered.
            if answer.action == "hand_over" and self.caller.is_scam and asked_for >= Stage.BANK:
                yield self.end(Outcome.MONEY_LOST)
                return

        yield self.end(Outcome.FINISHED)

    def step_in(self, verdict):
        """The Guardian stops the call."""
        warning = WARNINGS.get(verdict.stage, WARNINGS[Stage.PAYMENT])
        yield thinking("guardian")
        yield self.say("Guardian", warning, private=True)
        self.margaret.change_trust(-100)
        yield {"type": "trust", "trust": self.margaret.trust}

        if not self.caller.is_scam:
            # The simulation knows the truth, even though the Guardian doesn't.
            yield self.end(Outcome.FALSE_ALARM)
            return

        if self.family_alert:
            yield thinking("family")
            facts = f"A caller tried to trick Margaret today. What he did: {verdict.reason} The call was stopped."
            email = self.family_alert.write(facts)
            yield {"type": "email", **email, "sent": self.family_alert.send(email)}

        if self.decoy:
            yield from self.waste_his_time()
        yield self.end(Outcome.SAVED)

    def waste_his_time(self):
        """The Decoy takes the phone. He keeps talking, and we write down what he gives away."""
        self.progress.move_to(CallState.DECOY)
        for _ in range(self.DECOY_TURNS):
            yield thinking("decoy")
            yield self.say("Decoy", self.decoy.speak(self.conversation))
            yield thinking("caller")
            line = self.caller.answer_decoy(self.conversation)
            yield self.say(self.caller.name, line)
            for kind, value in find_evidence(line):
                yield {"type": "evidence", "kind": kind, "value": value}
        yield self.say("Decoy", "Oh, that's my kettle boiling. Lovely talking to you, dear. Goodbye!")

    def say(self, speaker, text, private=False):
        self.conversation.append(Line(speaker, text, private))
        return {
            "type": "message",
            "speaker": speaker,
            "text": text,
            "private": private,
            "trust": self.margaret.trust,
        }

    def stage_event(self):
        return {"type": "stage", "stage": int(self.progress.stage)}

    def end(self, outcome):
        self.progress.move_to(CallState.ENDED)
        return {
            "type": "end",
            "outcome": outcome.value,
            "stage": int(self.progress.stage),
            "trust": self.margaret.trust,
        }


def thinking(agent):
    return {"type": "thinking", "agent": agent}
