"""Pick real, verbatim user quotes. The wording is never edited: a quote is either a whole review or one whole
sentence copied out of it, so every quote can be found in the CSV (checked by `is_verbatim`)."""
from __future__ import annotations

import re

from pulse import reviews as rv
from pulse.reviews import MASK, Review

_ABUSE = re.compile(r"\b(fuck\w*|shit\w*|bastard|bitch\w*|chutiy\w*|madarchod|behenchod|gaand\w*|bc|mc)\b", re.I)
_SENT = re.compile(r"(?<=[.!?])\s+|\n+")


def readable(text: str, lo: int = 6, hi: int = 28) -> bool:
    """English, a quotable length, no masked personal data, not shouting, not abusive."""
    n = rv.word_count(text)
    if not lo <= n <= hi or MASK in text or _ABUSE.search(text) or rv.is_hinglish(text) or not rv.is_english_like(text):
        return False
    letters = [c for c in text if c.isalpha()]
    return bool(letters) and sum(c.isupper() for c in letters) / len(letters) < 0.35


def quote_from(r: Review, prefer: re.Pattern | None = None) -> str | None:
    """The whole review if it is short enough, else the first readable sentence matching `prefer`."""
    if readable(r.text, lo=7):
        return r.text
    if prefer is not None:
        for s in _SENT.split(r.text):
            s = s.strip()
            if prefer.search(s) and readable(s):
                return s
    return None


def pick(reviews: list[Review], order: list[int], n: int = 1, taken: set[str] | None = None,
         prefer: re.Pattern | None = None) -> list[dict]:
    """First n quotable reviews following `order` (indices into `reviews`, best first)."""
    taken = taken if taken is not None else set()
    out = []
    for i in order:
        r = reviews[i]
        if r.id in taken:
            continue
        q = quote_from(r, prefer)
        if not q:
            continue
        taken.add(r.id)
        out.append({"text": q, "rating": r.rating, "date": r.date, "id": r.id})
        if len(out) == n:
            break
    return out


def is_verbatim(quote: str, reviews: list[Review]) -> bool:
    return any(quote in r.text for r in reviews)
