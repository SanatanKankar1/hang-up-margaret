"""Watch a call in the terminal, without the website or the database.

    python play.py                          a trusting Margaret, with the Guardian
    python play.py refund lonely --alone    another scam, another mood, no Guardian
"""

import argparse
import sys

from app.ai_model import AIError, load_model
from app.callers import CALLERS
from app.characters import Decoy, Margaret, make_caller
from app.config import settings
from app.director import Director
from app.guardian import Guardian
from app.helpers import FamilyAlert, LinkChecker, ScamExpert


def show(event):
    kind = event["type"]
    if kind == "message":
        private = " (only Margaret hears this)" if event["private"] else ""
        print(f"\n{event['speaker']}{private}: {event['text']}")
    elif kind == "verdict":
        print(f"    [Guardian: {event['action']}, risk {event['risk']}] {event['reason']}")
    elif kind == "evidence":
        print(f"    [Evidence] {event['kind']}: {event['value']}")
    elif kind == "email":
        print(f"\n--- Message to Emma ---\n{event['body']}")
    elif kind == "end":
        print(f"\n=== {event['outcome'].replace('_', ' ').capitalize()} ===")


def main():
    parser = argparse.ArgumentParser(description="Watch someone phone Margaret.")
    parser.add_argument("caller", nargs="?", default="tech_support", choices=list(CALLERS))
    parser.add_argument("mood", nargs="?", default="trusting", choices=list(Margaret.MOODS))
    parser.add_argument("--alone", action="store_true", help="Margaret has no Guardian")
    choice = parser.parse_args()

    sys.stdout.reconfigure(encoding="utf-8")
    model = load_model(settings)
    guardian = None if choice.alone else Guardian(model, ScamExpert(model), LinkChecker())
    director = Director(
        make_caller(choice.caller, model),
        Margaret(choice.mood, model),
        guardian=guardian,
        decoy=Decoy(model),
        family_alert=FamilyAlert(model, settings),
    )
    try:
        print("Waking up the AI. The first time can take a minute or two...", flush=True)
        model.wake_up()
        for event in director.run():
            show(event)
    except AIError as problem:
        raise SystemExit(str(problem))


if __name__ == "__main__":
    main()
