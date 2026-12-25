"""Keeps the simulation harmless: nothing real goes out, and no secrets come in."""

import re

REAL_BRANDS = r"\b(microsoft|windows support|apple|amazon|google|paypal|norton|mcafee|geek squad|walmart|target|best buy|anydesk|teamviewer)\b"
PHONE = r"(?<![\w$])\+?\d[\d\s().-]{5,}\d"
WEBSITE = r"\b(?:https?://)?(?:[a-z0-9-]+\.)+(?:com|net|org|info|co|io|us|uk|gov|site|online|support|help|xyz|top|live|example)\b(?:/\S*)?"
EMAIL = r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b"


def scrub(line):
    """Swap anything that could be real for something that can't be.

    Numbers 555-0100 to 555-0199 and names ending in .example are reserved for fiction,
    so they never reach a real person or website.
    """
    line = re.sub(REAL_BRANDS, "TechCare", line, flags=re.IGNORECASE)

    def fake_email(match):
        name = match.group().split("@")[0]
        return f"{name}@techcare.example"

    def fake_website(match):
        address = re.sub(r"^https?://", "", match.group().lower())
        host = address.split("/")[0]
        return host if host.endswith(".example") else host.rsplit(".", 1)[0].replace(".", "-") + ".example"

    def fake_phone(match):
        digits = re.sub(r"\D", "", match.group())
        return f"555-01{digits[-2:]}"

    line = re.sub(EMAIL, fake_email, line)
    line = re.sub(r"(?<!@)" + WEBSITE, lambda m: m.group() if "@" in m.group() else fake_website(m), line)
    return re.sub(PHONE, fake_phone, line)


def hide_numbers(text):
    """Practice mode: people may type a real code by habit, so blank out long numbers."""
    return re.sub(r"\d(?:[\s-]?\d){3,}", "[number hidden]", text)
