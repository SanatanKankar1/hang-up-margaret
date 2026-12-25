"""Saving calls, and reading them back."""

from sqlalchemy import select, text
from sqlalchemy.orm import selectinload

from app.models import Alert, Call, Evidence, Message, now
from app.stages import Outcome


class CallRecorder:
    """Listens to one call's events and writes the important ones down."""

    def __init__(self, sessions, **details):
        self.sessions = sessions
        self.last_message_id = None
        self.ended = False
        self.seen = set()
        with sessions.begin() as db:
            call = Call(**details)
            db.add(call)
            db.flush()  # sends the INSERT now, so the database gives us the id
            self.call_id = call.id

    def record(self, event):
        save = getattr(self, f"_save_{event['type']}", None)
        if save:
            # begin() is a transaction: everything inside is saved together, or not at all.
            with self.sessions.begin() as db:
                save(db, event)

    def _save_message(self, db, event):
        message = Message(
            call_id=self.call_id, speaker=event["speaker"], text=event["text"], trust=event["trust"]
        )
        db.add(message)
        db.flush()
        self.last_message_id = message.id

    def _save_verdict(self, db, event):
        if event["action"] == "allow":
            return
        for trick in event["tricks"] or ["Sounded wrong to the AI"]:
            db.add(
                Alert(
                    message_id=self.last_message_id,
                    trick=trick[:200],
                    risk=event["risk"],
                    reason=event["reason"],
                    stopped_call=event["action"] == "stop",
                )
            )

    def _save_evidence(self, db, event):
        item = (event["kind"], event["value"][:200])
        if item not in self.seen:
            self.seen.add(item)
            db.add(Evidence(call_id=self.call_id, kind=item[0], value=item[1]))

    def _save_end(self, db, event):
        call = db.get(Call, self.call_id)
        call.outcome = event["outcome"]
        call.final_stage = event["stage"]
        call.ended_at = now()
        self.ended = True

    def close(self, outcome=Outcome.LEFT):
        """If nothing ended the call properly, write down why it stopped."""
        if not self.ended:
            with self.sessions.begin() as db:
                call = db.get(Call, self.call_id)
                call.outcome, call.ended_at = outcome.value, now()
            self.ended = True


def recent_calls(sessions, limit=20):
    with sessions() as db:
        calls = db.scalars(select(Call).where(Call.outcome.is_not(None)).order_by(Call.id.desc()).limit(limit))
        return [_summary(call) for call in calls]


def one_call(sessions, call_id):
    # selectinload fetches all messages in one extra query, not one query for each message.
    query = (
        select(Call)
        .where(Call.id == call_id)
        .options(selectinload(Call.messages).selectinload(Message.alerts), selectinload(Call.evidence))
    )
    with sessions() as db:
        call = db.scalar(query)
        if call is None:
            return None
        return {
            **_summary(call),
            "messages": [
                {
                    "speaker": m.speaker,
                    "text": m.text,
                    "trust": m.trust,
                    "alerts": [{"trick": a.trick, "risk": a.risk, "reason": a.reason} for a in m.alerts],
                }
                for m in call.messages
            ],
            "evidence": [{"kind": e.kind, "value": e.value} for e in call.evidence],
        }


def _summary(call):
    return {
        "id": call.id,
        "mode": call.mode,
        "caller": call.caller,
        "is_scam": call.is_scam,
        "mood": call.mood,
        "guardian_on": call.guardian_on,
        "outcome": call.outcome,
        "started_at": call.started_at.isoformat(),
    }


# With the Guardian and without him: how often did Margaret lose money?
WITH_AND_WITHOUT = """
SELECT guardian_on,
       COUNT(*) AS calls,
       SUM(CASE WHEN outcome = 'money_lost' THEN 1 ELSE 0 END) AS money_lost,
       SUM(CASE WHEN outcome = 'saved' THEN 1 ELSE 0 END) AS saved
FROM calls
WHERE mode = 'watch' AND is_scam AND outcome IN ('saved', 'money_lost', 'hung_up', 'finished')
GROUP BY guardian_on
ORDER BY guardian_on
"""

# Which tricks come up in the most calls?
TOP_TRICKS = """
SELECT alerts.trick, COUNT(DISTINCT messages.call_id) AS calls
FROM alerts
JOIN messages ON messages.id = alerts.message_id
JOIN calls ON calls.id = messages.call_id
WHERE calls.is_scam
GROUP BY alerts.trick
ORDER BY calls DESC, alerts.trick
LIMIT 6
"""

def stats(sessions):
    with sessions() as db:

        def rows(sql):
            return [dict(row) for row in db.execute(text(sql)).mappings()]

        return {
            "with_and_without": [{**r, "guardian_on": bool(r["guardian_on"])} for r in rows(WITH_AND_WITHOUT)],
            "top_tricks": rows(TOP_TRICKS),
        }
