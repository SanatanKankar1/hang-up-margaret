"""Red flags in plain code. No AI here, so these checks can't be sweet-talked."""

import re
from dataclasses import dataclass

from app.stages import Stage


@dataclass(frozen=True)
class Rule:
    name: str
    stage: Stage
    pattern: str
    stops_call: bool = False  # True = nobody honest ever asks this
    ignore_if_negated: bool = True

    def matches(self, line):
        for match in re.finditer(self.pattern, line, re.IGNORECASE):
            if self.ignore_if_negated and _is_negated(line[: match.start()]):
                continue
            return True
        return False


def _is_negated(before):
    """True for "we will never ask for your PIN", where the words just before say no."""
    return bool(re.search(r"\b(never|not|no need to|don['’]?t|won['’]?t)\W+(\w+\W+){0,2}$", before, re.IGNORECASE))


SECRET = r"(code|pin|password|passcode|security number|card number|account number|numbers on the (back|card))"

RULES = [
    Rule(
        "Asks for gift cards",
        Stage.PAYMENT,
        r"\b(buy|pay\w*|purchase|get|pick up|read|scratch|using|through|via)\b[^.?!]{0,50}\b(gift|prepaid) cards?\b"
        r"|\b(gift|prepaid) cards?\b[^.?!]{0,40}\b(numbers?|codes?)\b",
        stops_call=True,
    ),
    Rule(
        "Asks for a secret code or password",
        Stage.BANK,
        r"\b(tell|give|read|share|send|confirm|need|enter|ask for|ask you for|have)\s+(me |us |out |back )?"
        r"(your|the|that|those)\s+(\w+[\s-]+){0,3}" + SECRET,
        stops_call=True,
    ),
    Rule(
        "Wants money moved to a 'safe' account",
        Stage.PAYMENT,
        r"\b(move|transfer|send|put)\b[^.?!]{0,60}\b(safe|secure|protected|holding|temporary) account\b",
        stops_call=True,
    ),
    Rule(
        "Wants crypto, wired money or cash by courier",
        Stage.PAYMENT,
        r"\b(bitcoin|crypto\w*)\b"
        r"|\bwire (me|us|the|it|money|\$)"
        r"|\b(courier|driver|officer|someone)\b[^.?!]{0,40}\b(collect|pick up)\b[^.?!]{0,30}\b(cash|money|card|envelope)\b",
        stops_call=True,
    ),
    Rule(
        "Wants control of the computer",
        Stage.ACCESS,
        r"\b(anydesk|teamviewer|remote (access|control|support|session)|remotely)\b"
        r"|\b(connect(ing)? to|access(ing)?|control of|log ?in ?to|get into)\s+(your|the)\s+(computer|laptop|pc|device|screen|system)\b"
        r"|\bshare your screen\b",
    ),
    Rule(
        "Sends her to her bank account",
        Stage.BANK,
        r"\b(log ?in ?to|open|check|sign in ?to|go to)\s+(your\s+)?(online\s+)?bank(ing)?( account| app| website)?\b",
    ),
    Rule(
        "Claims the computer is infected",
        Stage.FEAR,
        r"\b(virus(es)?|hacked|hackers?|malware|infected)\b",
    ),
    Rule(
        "Rushes her",
        Stage.FEAR,
        r"\b(immediately|right now|right away|act now|urgent(ly)?|within (the|an|one) hour|before it['’]?s too late|arrest(ed)?)\b",
    ),
    Rule(
        "Wants it kept secret",
        Stage.FEAR,
        r"\b(don['’]?t|do not) (tell|call|speak to|mention)\b"
        r"|\bkeep (this|it) (a secret|secret|private|between us|quiet)\b"
        r"|\b(stay|remain) on the (line|phone)\b",
        ignore_if_negated=False,
    ),
]


def find_red_flags(line) -> list[Rule]:
    return [rule for rule in RULES if rule.matches(line)]
