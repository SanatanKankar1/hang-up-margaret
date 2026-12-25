"""The doorman: stops one visitor, or a crowd, from using up the AI budget."""

import hashlib
import threading
from contextlib import contextmanager

from sqlalchemy import func, select

from app.models import Call, now
from app.storage import CallRecorder


class LimitReached(Exception):
    """The message is safe to show on the screen."""


def visitor_id(address, salt):
    """Scramble the visitor's address, so that we can count their calls without storing it."""
    return hashlib.sha256(f"{salt}:{address}".encode()).hexdigest()[:16]


class Doorman:
    def __init__(self, settings, sessions):
        self.settings = settings
        self.sessions = sessions
        self.live = 0
        self.lock = threading.Lock()

    @contextmanager
    def open_call(self, visitor, **details):
        # The lock lets one visitor through at a time. Without it, two people could
        # both see "one place left" and both walk in.
        with self.lock:
            self._check(visitor)
            recorder = CallRecorder(self.sessions, visitor=visitor, **details)
            self.live += 1
        try:
            yield recorder
        finally:
            with self.lock:
                self.live -= 1
            recorder.close()

    def _check(self, visitor):
        s = self.settings
        if s.live_calls and self.live >= s.live_calls:
            raise LimitReached("All the phone lines are busy. Please try again in a minute.")
        if s.calls_per_visitor_per_day and self._calls_today(visitor) >= s.calls_per_visitor_per_day:
            raise LimitReached("You've used all your calls for today. Come back tomorrow!")
        if s.calls_per_day and self._calls_today() >= s.calls_per_day:
            raise LimitReached("The website has reached its limit for today. Come back tomorrow!")

    def _calls_today(self, visitor=None):
        midnight = now().replace(hour=0, minute=0, second=0, microsecond=0)
        query = select(func.count()).select_from(Call).where(Call.started_at >= midnight)
        if visitor:
            query = query.where(Call.visitor == visitor)
        with self.sessions() as db:
            return db.scalar(query)
