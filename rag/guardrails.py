"""Guardrails: PII detection and intent classification. Runs BEFORE retrieval/LLM.

Nothing matched here is ever logged or stored.
"""
from __future__ import annotations

import re

import config

PII_PATTERNS = {
    "email": re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"),
    "PAN": re.compile(r"\b[A-Za-z]{5}\d{4}[A-Za-z]\b"),
    "Aadhaar": re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b"),
    "phone number": re.compile(r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{9}(?!\d)"),
    "OTP": re.compile(r"\botp\b[^\n]{0,20}\d{4,8}|\b\d{4,8}\b[^\n]{0,12}\botp\b", re.I),
    "account number": re.compile(r"(?<!\d)\d{9,18}(?!\d)"),
}

ADVICE_PATTERNS = [
    r"\b(should|shall|must|could|would)\s+(i|we)\b",   # "can I ..." is usually eligibility ("can I invest via the exchange?")
    r"\b(is|are)\s+(it|this|that|they)?\s*(a\s+)?(good|bad|safe|wise|worth|right)\b",
    r"\b(good|bad|safe|wise|risky|right)\s+(investment|fund|choice|option|idea|time|buy|scheme)\b",
    r"\bworth\s+(buying|investing|it)\b",
    r"\bwhich\s+(one\s+)?(fund|scheme|is|are)?\s*(is\s+|are\s+)?(the\s+)?(best|better|top)\b",
    r"\b(best|top|better|safest)\s+(fund|scheme|mutual fund|option|choice)s?\b",
    r"\b(safe|safer|safest|risky|riskier)\b",
    r"\b(good|bad|great|worth|wise)\b[^.?]{0,25}\binvest",
    r"\bbetter\s+than\b",
    r"\brecommend\w*\b",
    r"\bsuggest\w*\b",
    r"\badvice\b|\badvise\b",
    r"\b(buy|sell|hold|exit)\s+(this|that|it|now|or)\b",   # "how do I redeem my units?" is a process question, not advice
    r"\bmy\s+portfolio\b|\basset\s+allocation\b|\ballocate\b",
    r"\bwhich\s+(one\s+)?(should|to)\b",
]
PERFORMANCE_PATTERNS = [
    r"\breturns?\b", r"\bcagr\b", r"\bxirr\b", r"\bperform\w*", r"\boutperform\w*",
    r"\bbeat\w*\b", r"\bprofit\w*", r"\bgrowth rate\b", r"\balpha\b", r"\bsharpe\b",
    r"\bhow much (will|would|can)\b", r"\bgrow\b",
]
ADVICE_RE = [re.compile(p, re.I) for p in ADVICE_PATTERNS]
PERF_RE = [re.compile(p, re.I) for p in PERFORMANCE_PATTERNS]
CAPITAL_GAINS_RE = re.compile(r"capital[\s-]*gains?", re.I)  # "capital gains statement" is factual

LINK_EDU = {"label": config.EDUCATION_LABEL, "url": config.EDUCATION_LINK}
LINK_FACTSHEET = {"label": config.FACTSHEET_LABEL, "url": config.FACTSHEET_LINK}


def detect_pii(text: str) -> str | None:
    for name, rx in PII_PATTERNS.items():
        if rx.search(text):
            return name
    return None


def classify(text: str) -> str:
    """Return 'advice', 'performance' or 'factual'."""
    t = CAPITAL_GAINS_RE.sub("capital-gains-statement", text)
    if any(r.search(t) for r in ADVICE_RE):
        return "advice"
    if any(r.search(t) for r in PERF_RE):
        return "performance"
    return "factual"


def check(question: str) -> dict | None:
    """Return a ready-made response dict if the question must be short-circuited."""
    pii = detect_pii(question)
    if pii:
        return {
            "type": "pii_rejected",
            "answer": f"For your safety, please don't share personal details such as a {pii}. "
                      "I can't accept or store them. Ask me a general question about HDFC Mutual Fund schemes instead.",
            "citation": None,
            "last_updated": None,
        }
    intent = classify(question)
    if intent == "advice":
        return {
            "type": "refusal",
            "answer": "I can only share facts about HDFC Mutual Fund schemes and can't give investment advice "
                      "or recommendations. For help with investing decisions, please see this educational resource.",
            "citation": LINK_EDU,
            "last_updated": None,
        }
    if intent == "performance":
        return {
            "type": "performance",
            "answer": "I don't compute, compare or comment on returns or performance. "
                      "Please refer to the official factsheet for scheme performance details.",
            "citation": LINK_FACTSHEET,
            "last_updated": None,
        }
    return None
