import json
import os
import re
from dataclasses import dataclass
from urllib.request import Request, urlopen

from rapidfuzz import fuzz, process

LOCATIONS = {
    "Joe's Pizza - Main St": "12 Main St",
    "Joe's Pizza - West": "94 West Rd",
    "Harbor Grill": "7 Bay Ave",
}
EXPAND = {"st": "street", "rd": "road", "ave": "avenue", "chkn": "chicken"}


def normalize(value):
    tokens = re.findall(r"\w+", value.casefold().replace("'", "").replace("’", ""))
    return " ".join(EXPAND.get(t, t) for t in tokens)


@dataclass(frozen=True)
class Match:
    venue: str | None
    score: float
    review: str = ""


def review(name, candidate):
    """Advisory only. Send no order or payment details."""
    key = os.getenv("GEMINI_API_KEY")
    if key:
        prompt = "Same restaurant brand? Reply YES or NO. Names: " + json.dumps([name, candidate])
        request = Request(
            "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent",
            data=json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode(),
            headers={"Content-Type": "application/json", "x-goog-api-key": key},
        )
        try:
            with urlopen(request, timeout=5) as response:
                answer = json.load(response)["candidates"][0]["content"]["parts"][0]["text"]
                if answer in ("YES", "NO"):
                    return "Gemini " + answer
        except (OSError, ValueError, LookupError, TypeError):
            pass
    shared = set(normalize(name).split()) & set(normalize(candidate).split())
    return "mock possible" if shared else "mock unlikely"


def match(name, address):
    # Require a known street address to avoid merging neighboring branches.
    candidates = [v for v, a in LOCATIONS.items() if normalize(a) == normalize(address)]
    if not candidates or not normalize(name):
        return Match(None, 0)
    candidate, score, _ = process.extractOne(name, candidates, processor=normalize,
                                             scorer=fuzz.ratio)
    if score >= 85:
        return Match(candidate, score)
    if score >= 70:
        return Match(None, score, f"{candidate}: {review(name, candidate)}")
    return Match(None, score)
