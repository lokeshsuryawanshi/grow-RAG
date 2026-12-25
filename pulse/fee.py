"""Step 1c: find the fee or charge users are most confused about.

Every review that mentions a fee is assigned to ONE fee family (specific families first, then the general
"brokerage and other charges on each trade" family). A review counts as *confused* when it is low-rated (1 to 3 stars)
and also uses language of surprise or opacity ("hidden", "deducted", "not shown", "without informing", "why was ...").
"Too expensive" alone is not confusion. The family with the most confused reviews wins.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from pulse import quotes, reviews as rv
from pulse.reviews import Review


@dataclass(frozen=True)
class Family:
    id: str
    name: str
    pattern: re.Pattern
    query: str                 # what to look up in the official fee sources
    faq: bool = False          # answer from the HDFC fund FAQ index instead (mutual fund fees)


def _rx(p: str) -> re.Pattern:
    return re.compile(p, re.I)


_FEE_WORD = r"brok\w*age|brokrage|brokerege|brockerage|brokarage|\bcharg\w*|\bfees?\b|\bdp\b|\bgst\b|\bstt\b|stamp duty|commission|contract note"

# Specific families are checked first; the last one catches any remaining fee mention.
FAMILIES: list[Family] = [
    Family("exit_load", "Mutual fund exit load", _rx(r"exit\s*load"), "exit load on mutual fund units redeemed early", faq=True),
    Family("mtf_interest", "MTF interest and charges", _rx(r"\bmtf\b|margin trading|pay later|interest (charge|rate)|charged (me )?interest"),
           "MTF margin trading facility interest and brokerage charges"),
    Family("auto_square_off", "Auto square-off charges", _rx(r"square[- ]?off.{0,40}(charge|fee|₹|rs\b)|(charge|fee|₹|rs\b).{0,40}square[- ]?off"),
           "auto square-off charges for open intraday positions"),
    Family("pledge", "Pledge and unpledge charges", _rx(r"\bpledge|unpledge"), "pledge and unpledge charges per ISIN"),
    Family("platform_api", "API, platform and subscription fees", _rx(r"\bapi\b.{0,30}(charge|fee|subscri)|subscription|auto.?renew|platform fee|convenience fee"),
           "API charges platform fee subscription"),
    Family("withdrawal", "Withdrawal and payment charges", _rx(r"withdraw\w*.{0,25}(charge|fee|gst)|(charge|fee|gst).{0,25}withdraw"),
           "withdrawal charges GST"),
    Family("trade_charges", "Brokerage and other charges on each trade", _rx(_FEE_WORD),
           "brokerage DP charges on sell GST statutory charges STT stamp duty exchange transaction charges per trade"),
]

# Language of surprise or opacity. Anger words ("scam", "loot") and plain "too high" are deliberately NOT here.
CONFUSION = _rx(
    r"hidden|unexpected|surpris|confus|unclear|not (very |at all )?(clear|clearly|transparent)|transparen|"
    r"(not|never|n't) (properly |clearly |even )?(shown|show|showing|explain\w*|mention\w*|told|tell|informed?|inform\w*|disclos\w*|visible|aware|know)|"
    r"without (my |any |prior |asking |even )?(consent|notice|informing|intimation|telling|permission|knowing|warning)|"
    r"why (is|are|was|were|did|do|does|they|am|have)\b|deduct\w*|extra (charge|money|amount|fee)|unnecessar\w*|"
    r"didn.?t know|did not know|misleading|no idea|double (charge|deduct)|charged (me )?(twice|for)|"
    r"contract note|different (kinds|types) of charges|can.?t (understand|see|find)"
)


def family_of(text: str) -> Family | None:
    for f in FAMILIES:
        if f.pattern.search(text):
            return f
    return None


def detect(reviews: list[Review], recent_since: str | None = None) -> dict:
    """`reviews`: the reviews to scan (any language, 3+ words). Returns the ranking, the winner and its evidence."""
    stats = {f.id: {"mentions": 0, "low": 0, "confused": 0, "reviews": []} for f in FAMILIES}
    for r in reviews:
        f = family_of(r.text)
        if not f:
            continue
        s = stats[f.id]
        s["mentions"] += 1
        if r.rating <= rv.ISSUE_MAX_RATING:
            s["low"] += 1
            if CONFUSION.search(r.text):
                s["confused"] += 1
                s["reviews"].append(r)
    ranking = sorted(FAMILIES, key=lambda f: (stats[f.id]["confused"], stats[f.id]["low"]), reverse=True)
    top = ranking[0]
    s = stats[top.id]
    # Evidence: most-helpful first, then the readable ones that can be quoted whole.
    ev = sorted(s["reviews"], key=lambda r: (-r.helpful, rv.word_count(r.text)))
    recent = sum(1 for r in s["reviews"] if recent_since and r.date >= recent_since)
    quoted = quotes.pick(ev, list(range(len(ev))), n=2, prefer=_rx(_FEE_WORD))
    return {
        "id": top.id, "name": top.name, "query": top.query, "faq": top.faq,
        "mentions": s["mentions"], "low_rated_mentions": s["low"], "confused_mentions": s["confused"],
        "scanned": len(reviews), "recent_confused": recent, "earlier_confused": s["confused"] - recent,
        "ranking": [{"id": f.id, "name": f.name, "mentions": stats[f.id]["mentions"], "low_rated": stats[f.id]["low"],
                     "confused": stats[f.id]["confused"]} for f in ranking],
        "evidence": [r for r in ev[:25]],                 # Review objects; fed to the summariser, not shown as quotes
        "quotes": quoted,
    }
