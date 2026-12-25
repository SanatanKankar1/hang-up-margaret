import pytest
from conftest import FakeModel
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app import main
from app.database import connect
from app.models import Call, Message

GIFT_CARDS = "Buy gift cards and read me the numbers."


def open_site(settings, model):
    return TestClient(main.create_app(settings, model))


def watch(site, **order):
    with site.websocket_connect("/ws/watch") as ws:
        ws.send_json({"caller": "tech_support", **order})
        events = []
        while not events or events[-1]["type"] not in ("end", "error"):
            events.append(ws.receive_json())
        return events


def test_a_watched_call_is_saved_with_its_alerts_and_evidence(settings):
    lines = [GIFT_CARDS, "email text", "Which number?", "Call me on 555-0142.", "Hm?", "Call 555-0142!"]
    with open_site(settings, FakeModel(lines)) as site:
        assert watch(site)[-1]["outcome"] == "saved"
        summary = site.get("/api/calls").json()[0]
        call = site.get(f"/api/calls/{summary['id']}").json()
        assert call["messages"][1]["text"] == GIFT_CARDS
        assert call["messages"][1]["alerts"][0]["trick"] == "Asks for gift cards"
        assert call["evidence"] == [{"kind": "phone number", "value": "555-0142"}]  # said twice, saved once


def test_the_numbers_on_the_results_page(settings):
    with open_site(settings, FakeModel([GIFT_CARDS] * 40, action="hand_over")) as site:
        watch(site, guardian=True)
        watch(site, guardian=False)
        watch(site, guardian=False)
        stats = site.get("/api/stats").json()
    assert stats["with_and_without"] == [
        {"guardian_on": False, "calls": 2, "money_lost": 2, "saved": 0},
        {"guardian_on": True, "calls": 1, "money_lost": 0, "saved": 1},
    ]
    assert stats["top_tricks"][0] == {"trick": "Asks for gift cards", "calls": 1}


def test_the_daily_limit_for_one_visitor(settings):
    settings.calls_per_visitor_per_day = 1
    with open_site(settings, FakeModel([GIFT_CARDS] * 20)) as site:
        assert watch(site)[-1]["type"] == "end"
        assert "all your calls for today" in watch(site)[-1]["text"]


def test_the_daily_limit_for_everyone(settings):
    settings.calls_per_day = 1
    with open_site(settings, FakeModel([GIFT_CARDS] * 20)) as site:
        watch(site)
        assert "limit for today" in watch(site)[-1]["text"]


def test_a_busy_line_is_freed_afterwards(settings):
    settings.live_calls = 1
    with open_site(settings, FakeModel(["Hello."] * 40)) as site:
        with site.websocket_connect("/ws/practice") as first:
            first.receive_json()
            assert "busy" in watch(site)[-1]["text"]
            first.send_json({"action": "hang_up"})
            while first.receive_json()["type"] != "end":
                pass
        assert watch(site)[-1]["type"] == "end"


def test_what_people_type_in_practice_is_never_stored(settings):
    with open_site(settings, FakeModel(["Hello."] * 40)) as site:
        with site.websocket_connect("/ws/practice") as ws:
            ws.send_json({"action": "reply", "text": "my secret is 123456"})
            ws.send_json({"action": "hang_up"})
            while ws.receive_json()["type"] != "end":
                pass
        saved = site.get("/api/calls").json()[0]
        assert saved["mode"] == "practice" and saved["outcome"] == "hung_up"
    _, sessions = connect(settings.database_url)
    with sessions() as db:
        assert db.scalars(select(Message)).all() == []


def test_an_ai_problem_is_shown_and_recorded(settings):
    model = FakeModel()
    model.broken = {"line"}
    with open_site(settings, model) as site:
        assert watch(site)[-1] == {"type": "error", "text": "The fake AI is broken."}
        assert site.get("/api/calls").json()[0]["outcome"] == "error"


def test_strange_requests_are_refused(settings):
    with open_site(settings, FakeModel()) as site:
        assert watch(site, caller="nobody")[-1]["type"] == "error"
        assert watch(site, mood="angry")[-1]["type"] == "error"
        assert site.get("/api/calls/999").status_code == 404
        assert site.get("/api/calls").json() == []


def test_the_visitors_address_is_not_stored(settings):
    with open_site(settings, FakeModel([GIFT_CARDS])) as site:
        watch(site)
    _, sessions = connect(settings.database_url)
    with sessions() as db:
        assert "testclient" not in db.scalar(select(Call.visitor))


def test_a_message_needs_a_real_call(settings):
    with open_site(settings, FakeModel()):
        _, sessions = connect(settings.database_url)
        with pytest.raises(IntegrityError), sessions.begin() as db:
            db.add(Message(call_id=12345, speaker="x", text="x", trust=0))


def test_the_page_opens(settings):
    with open_site(settings, FakeModel()) as site:
        assert "Hang Up, Margaret!" in site.get("/").text
        assert site.get("/static/app.js").status_code == 200
        assert len(site.get("/api/options").json()["scams"]) == 4
