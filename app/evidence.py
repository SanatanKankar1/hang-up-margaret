"""Pulls the useful facts out of what a scammer says."""

import re

PATTERNS = {
    "phone number": r"\b555-01\d\d\b",
    "email": r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b",
    "website": r"(?<![@\w.-])(?:[a-z0-9-]+\.)+example\b",
    "amount": r"\$\s?\d[\d,]*(?:\.\d\d)?",
    "payment method": r"\b(?:gift cards?|prepaid cards?|bitcoin|wire transfer|cash|bank transfer)\b",
}


def find_evidence(line) -> list[tuple[str, str]]:
    found = []
    for kind, pattern in PATTERNS.items():
        for match in re.finditer(pattern, line, re.IGNORECASE):
            item = (kind, match.group().lower().rstrip("s") if kind == "payment method" else match.group())
            if item not in found:
                found.append(item)
    return found
