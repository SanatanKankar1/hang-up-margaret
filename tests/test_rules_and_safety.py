import pytest

from app.evidence import find_evidence
from app.rules import find_red_flags
from app.safety import hide_numbers, scrub


def stops(line):
    return any(flag.stops_call for flag in find_red_flags(line))


@pytest.mark.parametrize("line", [
    "Please buy three gift cards from the store.",
    "Read me the numbers on the back of the gift card.",
    "Tell me the code we just sent you.",
    "Can you confirm your online banking password?",
    "Move your savings to a safe account.",
    "You can pay with Bitcoin.",
    "A courier will come to collect the cash.",
])
def test_requests_that_always_stop_the_call(line):
    assert stops(line)


@pytest.mark.parametrize("line", [
    "We will never ask for your PIN or password.",
    "Please don't share your code with anyone.",
    "Happy birthday! I've posted you a gift card.",
    "Your prescription is ready to collect.",
    "You can pay by card when you pick it up.",
])
def test_honest_lines_never_stop_the_call(line):
    assert not stops(line)


def test_a_no_in_front_does_not_hide_a_real_request():
    assert stops("Do not tell anyone and read me the code.")


def test_scrub_removes_everything_that_could_be_real():
    line = scrub("I'm from Microsoft. Call 212-867-5309, visit www.fix-pc.com or write to bob@gmail.com")
    assert "Microsoft" not in line and "867" not in line
    assert "555-0109" in line and "www-fix-pc.example" in line and "bob@techcare.example" in line


def test_scrub_leaves_money_and_normal_words_alone():
    line = "Say hello. I sent you $2,999 by mistake, and it is ten o'clock."
    assert scrub(line) == line


def test_evidence_is_found():
    found = find_evidence("Call 555-0142 or visit techcare-help.example and pay $500 in gift cards.")
    assert ("phone number", "555-0142") in found
    assert ("website", "techcare-help.example") in found
    assert ("amount", "$500") in found
    assert ("payment method", "gift card") in found


def test_long_numbers_are_hidden_in_practice():
    assert hide_numbers("My code is 482 913") == "My code is [number hidden]"
    assert hide_numbers("I am 74") == "I am 74"
