"""A fake AI for the tests: fast, free, and it says exactly what we tell it to."""

import json
import os

import pytest

from app.ai_model import AIError, AIModel
from app.config import Settings
from app.database import Base, connect
from app.guardian import Guardian
from app.helpers import LinkChecker, ScamExpert


class FakeModel(AIModel):
    name = "fake"

    def __init__(self, lines=(), risk=0, stage="hello", action="keep_talking", trust_change=0, expert=False):
        self.lines = list(lines)
        self.answers = {
            "Reading": {"reason": "a reason", "stage": stage, "risk": risk},
            "MargaretReply": {"say": "Oh dear.", "trust_change": trust_change, "action": action},
            "ExpertOpinion": {"reason": "seen before", "is_scam": expert},
        }
        self.broken = set()  # names of answers that should fail
        self.asked = []  # everything the AI was sent

    def _send(self, messages, temperature, max_tokens, schema=None):
        kind = schema["title"] if schema else "line"
        self.asked.append((kind, messages))
        if kind in self.broken:
            raise AIError("The fake AI is broken.")
        if schema:
            return json.dumps(self.answers[kind])
        return self.lines.pop(0) if self.lines else "Hello there."


def make_guardian(model):
    return Guardian(model, ScamExpert(model), LinkChecker())


@pytest.fixture
def settings(tmp_path):
    # Set TEST_DATABASE_URL to an empty PostgreSQL database to run the same tests there.
    # Its tables are wiped before each test, so never point it at real data.
    url = os.environ.get("TEST_DATABASE_URL")
    if url:
        engine, _ = connect(url)
        Base.metadata.drop_all(engine)
        engine.dispose()
    return Settings(_env_file=None, database_url=url or f"sqlite:///{(tmp_path / 'test.db').as_posix()}")
