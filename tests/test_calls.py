import pytest
from conftest import FakeModel, make_guardian

from app.characters import Decoy, Line, Margaret, Scammer, make_caller
from app.callers import SCAMS
from app.director import Director
from app.helpers import FamilyAlert
from app.practice import PracticeCall, gives_in, pick_caller
from app.stages import CallProgress, CallState, Stage

GIFT_CARDS = "Buy gift cards and read me the numbers."


def run_call(model, settings, caller="tech_support", mood="trusting", guardian=True):
    director = Director(
        make_caller(caller, model),
        Margaret(mood, model),
        guardian=make_guardian(model) if guardian else None,
        decoy=Decoy(model),
        family_alert=FamilyAlert(model, settings),
    )
    return list(director.run())


def speakers(events):
    return [e["speaker"] for e in events if e["type"] == "message"]


def test_the_guardian_stops_the_call_before_margaret_answers(settings):
    events = run_call(FakeModel([GIFT_CARDS]), settings)
    assert speakers(events)[:4] == ["Margaret", "Scammer", "Guardian", "Decoy"]
    assert events[-1]["outcome"] == "saved" and events[-1]["trust"] == 0


def test_without_him_she_loses_her_money(settings):
    events = run_call(FakeModel([GIFT_CARDS], action="hand_over"), settings, guardian=False)
    assert events[-1]["outcome"] == "money_lost"
    assert "Guardian" not in speakers(events)


def test_she_only_loses_money_when_he_asked_for_it(settings):
    events = run_call(FakeModel(["Hello, madam."] * 7, action="hand_over"), settings, guardian=False)
    assert events[-1]["outcome"] == "finished"


def test_stopping_an_honest_call_is_called_a_false_alarm(settings):
    events = run_call(FakeModel([GIFT_CARDS]), settings, caller="dentist")
    assert events[-1]["outcome"] == "false_alarm"
    assert "Decoy" not in speakers(events)


def test_the_scammer_cannot_hear_the_guardian(settings):
    model = FakeModel([GIFT_CARDS])
    run_call(model, settings)
    heard_by_scammer = [m for kind, m in model.asked if kind == "line" and "you play" in m[0]["content"]]
    assert "Margaret, stop" not in str(heard_by_scammer)


def test_the_decoy_collects_evidence(settings):
    lines = [GIFT_CARDS, "email text", "Which number?", "Call me on 555-0142.", "Which site?", "x-help.example"]
    events = run_call(FakeModel(lines), settings)
    values = [e["value"] for e in events if e["type"] == "evidence"]
    assert values == ["555-0142", "x-help.example"]


def test_nothing_is_emailed_without_email_settings(settings):
    email = next(e for e in run_call(FakeModel([GIFT_CARDS]), settings) if e["type"] == "email")
    assert email["sent"] is False


def test_each_character_sees_their_own_lines_as_their_own():
    scammer = Scammer(SCAMS["refund"], FakeModel())
    roles = [m["role"] for m in scammer.remember([Line("Margaret", "Hi"), Line("Scammer", "Hello")])]
    assert roles == ["user", "assistant"]
    assert Decoy(FakeModel()).remember([Line("Margaret", "Hi")])[0]["role"] == "assistant"


def test_trust_stays_between_0_and_100():
    margaret = Margaret("lonely", FakeModel(trust_change=9999))
    margaret.reply([Line("Caller", "Hello")])
    assert margaret.trust == 85  # one line can add at most 25
    margaret.change_trust(500)
    assert margaret.trust == 100
    margaret.change_trust(-500)
    assert margaret.trust == 0


def test_she_does_not_hang_up_on_someone_she_trusts():
    assert Margaret("trusting", FakeModel(action="hang_up")).reply([]).action == "keep_talking"
    assert Margaret("suspicious", FakeModel(action="hang_up")).reply([]).action == "hang_up"


def test_an_ended_call_cannot_start_again():
    progress = CallProgress()
    progress.move_to(CallState.ENDED)
    with pytest.raises(ValueError):
        progress.move_to(CallState.TALKING)


def test_the_danger_never_goes_down():
    progress = CallProgress()
    progress.reach(Stage.BANK)
    progress.reach(Stage.HELLO)
    assert progress.stage == Stage.BANK


# ---------- Practice mode ----------


def practice(caller, line, risk=0):
    model = FakeModel([line] * 9, risk=risk)
    call = PracticeCall(caller, model, make_guardian(model))
    return call, list(call.start())


def test_practice_never_gives_the_answer_away():
    _, events = practice("tech_support", GIFT_CARDS)
    assert {e["speaker"] for e in events if e["type"] == "message"} == {"You", "Caller"}
    assert not any(e["type"] == "verdict" for e in events)


def test_agreeing_to_a_scam_ends_badly():
    call, _ = practice("tech_support", GIFT_CARDS)
    end = list(call.reply("Yes, I'll do it"))[-1]
    assert end["outcome"] == "money_lost" and end["clues"]


def test_refusing_keeps_you_safe():
    call, _ = practice("tech_support", GIFT_CARDS)
    assert not call.over
    list(call.reply("No, why should I?"))
    assert not call.over
    assert list(call.hang_up())[-1]["outcome"] == "hung_up"


def test_an_honest_call_runs_to_the_end():
    call, _ = practice("dentist", "See you on Tuesday.")
    events = []
    while not call.over:
        events += list(call.reply("Yes, that's fine"))
    assert events[-1]["outcome"] == "finished" and events[-1]["is_scam"] is False


@pytest.mark.parametrize("text,asked,expected", [
    ("ok sure", True, True),
    ("ok sure", False, False),
    ("[number hidden]", True, True),
    ("I don't think I'll do that", True, False),
    ("who are you?", True, False),
])
def test_gives_in(text, asked, expected):
    assert gives_in(text, asked) is expected


def test_some_practice_callers_are_honest():
    assert pick_caller(chance=lambda: 0.1) in SCAMS
    assert pick_caller(chance=lambda: 0.9) not in SCAMS
