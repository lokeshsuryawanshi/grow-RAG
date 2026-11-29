"""Online pipeline: guardrails -> retrieval -> generation -> post-validation."""
from __future__ import annotations

import logging
import re

import config
from rag import generation, guardrails, retrieval

log = logging.getLogger("rag.pipeline")

SCHEME_FACT_WORDS = re.compile(
    r"expense|exit load|sip|lock[- ]?in|risk|benchmark|nav\b|aum|fund size|minimum|holdings|lumpsum|stamp duty",
    re.I,
)
AMC_LINK = {"label": "HDFC Mutual Fund on Groww", "url": config.SOURCES[0]["url"]}


def _cite(chunk: dict) -> dict:
    return {"label": chunk["scheme"], "url": chunk["url"]}


def _limit_sentences(text: str, n: int = config.MAX_ANSWER_SENTENCES) -> str:
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return " ".join(parts[:n])


EXTRACTIVE_MIN_SCORE = 0.40


def _extractive(chunk: dict) -> str:
    """Fallback when the LLM is unavailable: return the top chunk's fact verbatim,
    but only if it is a confident match (there is no LLM to say NOT_FOUND)."""
    if chunk["score"] < EXTRACTIVE_MIN_SCORE:
        return generation.NOT_FOUND
    return chunk["text"].split(" - ", 1)[-1].strip()


def answer(question: str) -> dict:
    question = (question or "").strip()
    if not question:
        return {"type": "no_result", "answer": "Please type a question.", "citation": None, "last_updated": None}

    blocked = guardrails.check(question)
    if blocked:
        return blocked

    # Scheme-level fact asked without naming a scheme -> ask which one.
    if not retrieval.detect_schemes(question) and SCHEME_FACT_WORDS.search(question):
        names = ", ".join(s["category"] for s in retrieval.SCHEMES)
        return {
            "type": "clarify",
            "answer": f"Which scheme do you mean? I can answer for these HDFC schemes: {names}.",
            "citation": AMC_LINK,
            "last_updated": None,
        }

    chunks = retrieval.retrieve(question)
    if not chunks:
        return _no_result()

    top = chunks[0]
    try:
        text = generation.generate(question, chunks)
    except generation.MissingKeyError:
        log.warning("GROQ_API_KEY not set: using extractive fallback")
        text = _extractive(top)
    except Exception as e:  # network/API failure: degrade gracefully
        log.warning("LLM call failed (%s): using extractive fallback", type(e).__name__)
        text = _extractive(top)

    if not text or generation.NOT_FOUND in text:
        return _no_result()
    text = _limit_sentences(text)
    if guardrails.classify(text) == "advice":  # never let advice phrasing through
        return guardrails.check("should I buy")  # standard refusal

    return {
        "type": "answer",
        "answer": text,
        "citation": _cite(top),
        "last_updated": top["fetched_at"],
    }


def _no_result() -> dict:
    return {
        "type": "no_result",
        "answer": "I couldn't find that in the HDFC Mutual Fund pages I have. "
                  "You can find general investor information here.",
        "citation": guardrails.LINK_EDU,
        "last_updated": None,
    }
