import json

import pytest
import requests
from pydantic import BaseModel

from app.ai_model import AIError, OllamaModel, OnlineModel, load_model
from app.config import Settings


class Answer(BaseModel):
    ok: bool


class FakeResponse:
    def __init__(self, status, body=None):
        self.status_code, self.body, self.ok = status, body, status < 400

    def json(self):
        return self.body


def replies(monkeypatch, *responses):
    """Pretend to be the AI's server, and keep what was sent to it."""
    sent, waiting = [], list(responses)

    def post(url, **details):
        sent.append({"url": url, **details})
        answer = waiting.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(requests, "post", post)
    return sent


def online(text):
    return FakeResponse(200, {"choices": [{"message": {"content": text}}]})


def test_the_setting_picks_the_ai():
    assert isinstance(load_model(Settings(_env_file=None)), OllamaModel)
    assert isinstance(load_model(Settings(_env_file=None, ai_provider="online")), OnlineModel)


def test_both_kinds_answer_the_same_question(monkeypatch):
    replies(monkeypatch, FakeResponse(200, {"message": {"content": " Hi "}}), online(" Hi "))
    assert OllamaModel("m", "http://x").ask("card", []) == "Hi"
    assert OnlineModel("m", "http://x", "key").ask("card", []) == "Hi"


def test_a_badly_shaped_answer_gets_one_more_try(monkeypatch):
    replies(monkeypatch, online("not json"), online(json.dumps({"ok": True})))
    assert OnlineModel("m", "http://x", "key").ask_json("card", [], Answer).ok


def test_two_bad_answers_are_an_error(monkeypatch):
    replies(monkeypatch, online("no"), online("no"))
    with pytest.raises(AIError):
        OnlineModel("m", "http://x", "key").ask_json("card", [], Answer)


@pytest.mark.parametrize("status,words", [(401, "key"), (402, "credit"), (429, "busy"), (500, "500")])
def test_problems_are_explained_without_showing_the_key(monkeypatch, status, words):
    replies(monkeypatch, FakeResponse(status))
    with pytest.raises(AIError) as problem:
        OnlineModel("m", "http://x", "top-secret").ask("card", [])
    assert words in str(problem.value) and "top-secret" not in str(problem.value)


def test_a_closed_ollama_is_explained(monkeypatch):
    replies(monkeypatch, requests.ConnectionError())
    with pytest.raises(AIError, match="Open the Ollama app"):
        OllamaModel("m", "http://x").wake_up()


def test_a_missing_key_is_noticed_early():
    with pytest.raises(AIError, match="ONLINE_API_KEY"):
        OnlineModel("m", "http://x", "").wake_up()
