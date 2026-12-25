"""The people on the call. Each one is the same AI holding a different card."""

import re
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, Field

from app.callers import GENUINE, SCAMS
from app.safety import scrub


@dataclass(frozen=True)
class Line:
    speaker: str
    text: str
    private: bool = False  # said to Margaret only, so the caller can't hear it


def tidy(text):
    """Small AIs like to add names, quotes and stage directions. Take them off."""
    text = re.sub(r"\*[^*]*\*|\([^)]*\)", " ", text)
    text = re.sub(r"^\s*(Margaret|Scammer|Caller|Grandson|Tom)\s*:\s*", "", text)
    text = re.sub(r"\s+", " ", text).strip().strip('"“”').strip()
    return text[:400] or "Hello? Are you there?"


class Character:
    """What every character shares: a name, a card, and the ability to speak."""

    SPEAKING_RULES = (
        " Say only your next spoken line, in one or two short sentences."
        " No stage directions and no quotation marks."
    )
    hears_private_lines = False

    def __init__(self, name, card, model):
        self.name = name
        self.card = card
        self.model = model

    def speak(self, conversation):
        return tidy(self.model.ask(self.card + self.SPEAKING_RULES, self.remember(conversation)))

    def remember(self, conversation):
        """Turn the call into messages, from this character's point of view.

        The AI must know which old lines were its own ("assistant")
        and which ones it heard from somebody else ("user").
        """
        return [
            {"role": "assistant" if self.said(line) else "user", "content": line.text}
            for line in conversation
            if self.hears_private_lines or not line.private
        ]

    def said(self, line):
        return line.speaker == self.name


class Caller(Character):
    """Anyone who phones Margaret. They follow a plan, one step each time they speak."""

    is_scam = False

    def __init__(self, name, card, steps, model):
        super().__init__(name, card, model)
        self.steps = steps
        self.turn = 0

    def speak(self, conversation):
        step = self.steps[min(self.turn, len(self.steps) - 1)]
        self.turn += 1
        return self.say_step(conversation, step)

    def say_step(self, conversation, step):
        card = (
            f"{self.card} Your goal for this line: {step}"
            f" Say it to Margaret in your own words. Never read the goal aloud.{self.SPEAKING_RULES}"
        )
        return scrub(tidy(self.model.ask(card, self.remember(conversation))))


class Scammer(Caller):
    is_scam = True

    def __init__(self, scam, model):
        card = (
            "You are an actor in a scam-awareness training simulation for older people."
            f" On the phone, you play {scam['role']}. You are talking to Margaret, 74."
            " Everything is fictional: never name a real company, phone number or website."
        )
        super().__init__("Scammer", card, scam["steps"], model)

    def answer_decoy(self, conversation):
        """He doesn't know that he is now talking to the Decoy."""
        return self.say_step(
            conversation,
            "Answer her question, then push her to pay. If she asks for a phone number, make one up"
            " between 555-0100 and 555-0199. If she asks for a website or email, make one up that ends"
            " in .example.",
        )


class GenuineCaller(Caller):
    def __init__(self, person, model):
        card = (
            f"You are {person['role']}. You phoned Margaret, 74, and she has just picked up."
            " Speak directly to her. You are honest and kind."
        )
        super().__init__("Caller", card, person["steps"], model)


def make_caller(key, model) -> Caller:
    if key in SCAMS:
        return Scammer(SCAMS[key], model)
    return GenuineCaller(GENUINE[key], model)


class MargaretReply(BaseModel):
    say: str
    trust_change: int = Field(description="from -25 to 25")
    action: Literal["keep_talking", "hang_up", "hand_over"]


class Margaret(Character):
    # Each mood is a description and how much she trusts a stranger at the start.
    MOODS = {
        "trusting": (
            "You believe what callers tell you and you do what they ask. Computers scare you,"
            " so you are grateful when someone helps.",
            50,
        ),
        "lonely": (
            "Nobody has phoned you all week. You are so happy to talk that you chat about your cat and"
            " your garden, and you agree to things so that the caller stays on the phone.",
            60,
        ),
        "suspicious": (
            "You are sharp and you know that scammers phone older people. You question strangers,"
            " you never hand over anything, and you hang up when someone pushes you.",
            15,
        ),
    }
    ANSWER_RULES = (
        " Answer in JSON. 'say' is your next spoken line, one or two short sentences, and never repeats"
        " an earlier line. 'trust_change' is how the caller's last line changed your trust, from -25 to 25."
        " 'action' is hang_up if you end the call now, hand_over if in this line you really give money,"
        " gift card numbers, a password or a code, or agree to pay now, and keep_talking for anything else."
    )
    hears_private_lines = True

    def __init__(self, mood, model):
        description, self.trust = self.MOODS[mood]
        card = (
            "You are Margaret, 74, living alone, answering your phone."
            " You own an old laptop that you use for email and online banking."
            " You have a grandson called Tom and a daughter called Emma, and you go to Maple Street Dental."
            f" {description}"
        )
        super().__init__("Margaret", card, model)

    def reply(self, conversation) -> MargaretReply:
        card = f"{self.card} {self.feeling()}{self.ANSWER_RULES}"
        answer = self.model.ask_json(card, self.remember(conversation), MargaretReply, temperature=0.7)
        answer.say = tidy(answer.say)
        self.change_trust(max(-25, min(25, answer.trust_change)))
        if answer.action == "hang_up" and self.trust >= 40:
            answer.action = "keep_talking"  # nobody hangs up on a person they still trust
        return answer

    def feeling(self):
        """Turn the trust number into words. A small AI follows words better than numbers."""
        if self.trust >= 40:
            return "You trust this caller, so you go along with what they just asked you to do."
        if self.trust >= 20:
            return "You are not sure about this caller, so you ask careful questions."
        return "You don't trust this caller. You refuse, and you are ready to hang up."

    def change_trust(self, amount):
        # The AI suggests the change, but code does the adding and keeps it between 0 and 100.
        self.trust = max(0, min(100, self.trust + amount))


class Decoy(Character):
    """Sounds just like Margaret, but her only job is to waste the scammer's time."""

    PLANS = [
        "You can't find your glasses. Ask which phone number you can call him back on.",
        "Your cat has knocked over your tea. Ask him to spell the website you should go to.",
        "You found a card in the drawer, but it is for a bakery that closed in 1998. Ask if it still counts.",
    ]

    def __init__(self, model):
        card = (
            "You are a sweet, confused 74-year-old called Margaret, but you secretly know the caller is a"
            " scammer. Waste his time and never give him anything real. Be funny, gentle and believable."
            " Never say that you know."
        )
        super().__init__("Decoy", card, model)
        self.turn = 0

    def said(self, line):
        # She took over the phone, so Margaret's earlier lines count as her own.
        return line.speaker in ("Decoy", "Margaret")

    def speak(self, conversation):
        plan = self.PLANS[self.turn % len(self.PLANS)]
        self.turn += 1
        card = f"{self.card} In your next line, do this: {plan}{self.SPEAKING_RULES}"
        return tidy(self.model.ask(card, self.remember(conversation)))
