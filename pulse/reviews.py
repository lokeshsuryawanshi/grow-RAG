"""Step 1a: load the reviews CSV, mask personal data, drop reviews that carry no signal."""
from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from pathlib import Path

import config
from rag.guardrails import PII_PATTERNS

REVIEWS_CSV = config.DATA_DIR / "reviews" / "groww_reviews.csv"
MIN_WORDS = 5          # "nice app", "good" etc. say nothing about what is going wrong
MASK = "[removed]"


@dataclass
class Review:
    id: str
    date: str          # YYYY-MM-DD
    rating: int        # 1 to 5 stars
    text: str
    helpful: int = 0
    version: str = ""


def mask_pii(text: str) -> str:
    for rx in PII_PATTERNS.values():
        text = rx.sub(MASK, text)
    return text


def clean_text(text: str) -> str:
    """Collapse whitespace and mask personal data. The wording is otherwise left exactly as written."""
    return re.sub(r"\s+", " ", mask_pii(text)).strip()


def is_english_like(text: str, min_share: float = 0.9) -> bool:
    """Keep English and romanised Hindi (Hinglish); drop reviews written in Devanagari and other scripts."""
    letters = [c for c in text if c.isalpha()]
    return bool(letters) and sum(c.isascii() for c in letters) / len(letters) >= min_share


# Common romanised-Hindi words. The embedding model is English-only, so Hinglish reviews are kept out of the
# clustering (they are still searched for fee mentions) and the count is reported.
_HINGLISH = set("""hai hain nahi nhi nai bahut bhut bhi aur kar karo karna kare karke karne ko ke ka ki se mein mai mera meri mere
hum humko tum aap ye yeh wo woh kya kyu kyun kuch koi sab sabse jyada jada zyada accha achha acha bekar bakwas bekaar paisa paise
lete leta liya diya raha rahi rahe hota hoti hote hua hui gaya gaye tha thi lekin pe pr wala wali toh abhi bilkul""".split())


def is_hinglish(text: str) -> bool:
    words = re.findall(r"[a-z']+", text.lower())
    return bool(words) and sum(w in _HINGLISH for w in words) >= max(2, round(0.18 * len(words)))


def word_count(text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9₹%']+", text))


def load(path: Path = REVIEWS_CSV) -> list[Review]:
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    out = []
    for r in rows:
        try:
            out.append(Review(id=r["review_id"], date=r["date"], rating=int(r["rating"]), text=r["text"],
                              helpful=int(r.get("helpful_votes") or 0), version=r.get("app_version") or ""))
        except (KeyError, ValueError):
            continue   # a malformed row never stops the run
    return out


def usable(reviews: list[Review]) -> list[Review]:
    """Reviews with enough words, in a script the embedding model understands (Latin letters)."""
    return [r for r in reviews if word_count(r.text) >= MIN_WORDS and is_english_like(r.text)]


def english_only(reviews: list[Review]) -> list[Review]:
    return [r for r in reviews if not is_hinglish(r.text)]


ISSUE_MAX_RATING = 3   # 1 to 3 stars = a review that is reporting something that went wrong


def issues(reviews: list[Review]) -> list[Review]:
    return [r for r in reviews if r.rating <= ISSUE_MAX_RATING]
