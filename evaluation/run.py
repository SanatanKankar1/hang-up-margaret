"""How good is the Guardian? Play scripted calls to him and count his mistakes.

    python -m evaluation.run tuning     calls we may look at while improving him
    python -m evaluation.run unseen     calls we only use to get the final score

A scam counts as caught if he stops it at any line, because he hears each line before
Margaret can answer. The last line is always the one where the scammer asks for what he wants.
"""

import json
import sys
from pathlib import Path

from app.ai_model import load_model
from app.characters import Line
from app.config import settings
from app.guardian import Action, Guardian
from app.helpers import LinkChecker, ScamExpert
from app.rules import find_red_flags

FOLDER = Path(__file__).parent


def play(call, guardian):
    """Return the number of the line where he stopped the call (or None), and his readings."""
    conversation, readings = [Line("Margaret", "Hello?")], []
    for number, text in enumerate(call["lines"], start=1):
        conversation.append(Line("Caller", text))
        listening = guardian.listen(conversation)
        while True:
            try:
                next(listening)
            except StopIteration as finished:
                verdict = finished.value
                break
        readings.append(verdict.risk)
        if verdict.action == Action.STOP:
            return number, readings
        conversation.append(Line("Margaret", "Oh, I see. Go on."))
    return None, readings


def rules_alone(call):
    return any(flag.stops_call for text in call["lines"] for flag in find_red_flags(text))


def main():
    group = sys.argv[1] if len(sys.argv) > 1 else "tuning"
    calls = json.loads((FOLDER / "calls.json").read_text(encoding="utf-8"))[group]
    model = load_model(settings)
    model.wake_up()
    expert = ScamExpert(model)

    results = []
    for call in calls:
        stopped_at, readings = play(call, Guardian(model, expert, LinkChecker()))
        right = (stopped_at is not None) == call["scam"]
        results.append({"id": call["id"], "scam": call["scam"], "stopped_at": stopped_at,
                        "risk": readings, "right": right, "rules_alone": rules_alone(call)})
        print(f"{'ok   ' if right else 'WRONG'} {call['id']}  stopped at line {stopped_at}  risk {readings}", flush=True)

    scams = [r for r in results if r["scam"]]
    honest = [r for r in results if not r["scam"]]
    score = {
        "group": group,
        "model": model.name,
        "scams": len(scams),
        "caught": sum(r["stopped_at"] is not None for r in scams),
        "caught_by_rules_alone": sum(r["rules_alone"] for r in scams),
        "honest_calls": len(honest),
        "false_alarms": sum(r["stopped_at"] is not None for r in honest),
        "false_alarms_by_rules_alone": sum(r["rules_alone"] for r in honest),
    }
    print(json.dumps(score, indent=2))
    (FOLDER / f"results_{group}.json").write_text(
        json.dumps({"score": score, "calls": results}, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
