"""Online pipeline: guardrails -> (instant facts | hybrid retrieval + streamed LLM) -> events.

`stream()` yields events for the API/UI:
    {"event": "meta",  ...response fields without the answer text...}
    {"event": "delta", "text": "..."}          (one or more)
    {"event": "done"}
`answer()` runs the same flow and returns one dict (used by tests and the CLI).
"""
from __future__ import annotations

import itertools
import logging
import re
from datetime import date
from typing import Iterator

import config
from rag import facts, generation, guardrails, retrieval, smalltalk

log = logging.getLogger("rag.pipeline")

FACT_KEYWORDS = {
    "expense_ratio": r"expense ratio|\bter\b|expense",
    "exit_load": r"exit[- ]?load",
    "entry_load": r"entry[- ]?load",
    "min_sip": r"(minimum|min\.?|smallest|least)\W+(\w+\W+){0,2}sip|sip\W+(\w+\W+){0,2}(minimum|min\b|amount)",
    "lock_in": r"lock[- ]?in",
    "riskometer": r"risk[- ]?o[- ]?meter|riskometer|risk level|risk rating",
    "benchmark": r"benchmark",
    "fund_manager": r"fund manager|who manages|who is managing|managed by|manager",
}
GENERIC_SCHEME_WORDS = re.compile(
    r"\b(nav|aum|fund size|holdings?|lumpsum|lump sum|minimum|plans?|options?|objective|stamp duty|cut[- ]?off)\b", re.I
)
# Asking for a part of the expense ratio (or the Regular plan) needs the TER report, not the one-number fact.
COMPONENT_RE = re.compile(r"brokerage|statutory|levies|\bgst\b|base expense|transaction cost|breakdown|components?|regular plan", re.I)
# Documents that are about mutual funds in general, not one scheme.
GENERAL_DOCS = {"SEBI circular", "AMFI FAQ", "FAQ page", "Service page", "Registrar page"}
GENERAL_MIN_SCORE = 0.5          # a general-document passage this similar (among the top 3) settles it
REGULATOR_DOCS = {"SEBI circular", "AMFI FAQ"}
REGULATOR_MIN_SCORE = 0.35       # regulator wording is formal, so its passages score lower for plain questions
FOLLOWUP_RE = re.compile(r"^(and|also|what about|how about|same for|then)\b", re.I)
OFF_TOPIC_MAX_SCORE = 0.42          # no fund words in the question and no passage this close: it is not about mutual funds
LAST_UPDATED_FMT = "%d %b %Y"
EDU = guardrails.LINK_EDU


def _fmt_date(iso: str | None) -> str | None:
    if not iso:
        return None
    try:
        return date.fromisoformat(iso).strftime(LAST_UPDATED_FMT)
    except ValueError:
        return iso


def _event(meta_type: str, citation=None, as_of=None, scheme=None, **extra) -> dict:
    return {"event": "meta", "type": meta_type, "citation": citation, "last_updated": _fmt_date(as_of),
            "scheme": scheme, **extra}


def _single(meta: dict, text: str) -> Iterator[dict]:
    yield meta
    yield {"event": "delta", "text": text}
    yield {"event": "done"}


def _fact_keys(question: str) -> list[str]:
    return [k for k, rx in FACT_KEYWORDS.items() if re.search(rx, question, re.I)]


def _scheme_citation(slug: str, fact: dict) -> dict:
    name = config.SCHEME_BY_SLUG[slug]["name"]
    return {"label": fact["source"] if "Fund Facts" in fact["source"] else f"{name} (Direct): HDFC scheme page", "url": fact["url"]}


def _canned(r: dict) -> Iterator[dict]:
    """A ready-made reply (small talk, off-topic, not found) as events."""
    yield from _single(_event(r["type"], r.get("citation"), title=r["title"], suggestions=r["suggestions"]), r["answer"])


def _no_result(question: str = "") -> Iterator[dict]:
    """Nothing in the documents answers it. Say so differently for "not covered" and "not about mutual funds at all"."""
    if question and not smalltalk.on_topic(question):
        yield from _canned(smalltalk.off_topic_reply())
        return
    r = smalltalk.not_found_reply()
    r["citation"] = {"label": EDU["label"], "url": EDU["url"]}
    yield from _canned(r)


def _clarify(question: str) -> Iterator[dict]:
    names = ", ".join(s["category"] for s in config.SCHEMES)
    yield from _single(
        _event("clarify", {"label": "HDFC Mutual Fund: explore schemes", "url": "https://www.hdfcfund.com/explore/mutual-funds"},
               choices=[{"slug": s["slug"], "label": s["name"]} for s in config.SCHEMES]),
        f"Which scheme do you mean? I can answer for HDFC {names}.",
    )


def _instant(keys: list[str], slugs: list[str]) -> Iterator[dict] | None:
    """Answer straight from the verified facts store (no LLM)."""
    store = facts.load()
    if len(slugs) == 1:
        slug = slugs[0]
        parts = [(k, store[slug][k]) for k in keys]
        if len({f["url"].split("#")[0] for _, f in parts}) > 1:
            return None  # facts from different documents -> one link wouldn't cover them: use RAG
        name = config.SCHEME_BY_SLUG[slug]["name"]
        text = " ".join(facts.render(k, name, f) for k, f in parts)
        return _single(_event("answer", _scheme_citation(slug, parts[0][1]), parts[0][1]["as_of"], slug, source="facts"), text)
    if len(keys) == 1:  # comparison of one fact across schemes
        k = keys[0]
        rows = []
        for slug in slugs:
            f = store[slug][k]
            rows.append({"scheme": config.SCHEME_BY_SLUG[slug]["name"], "value": facts.render(k, "", f).strip(), "url": f["url"],
                         "short": f["value"]})
        text = "Here is the comparison, with a source link for each scheme."
        meta = _event("comparison", {"label": rows[0]["scheme"] + ": source", "url": rows[0]["url"]},
                      min(store[s][k]["as_of"] for s in slugs), None, rows=rows, fact=k, source="facts")
        return _single(meta, text)
    return None


def _sentence_cutter(max_sentences: int):
    """Returns f(text_so_far) -> index where the Nth sentence ends (or None)."""
    pat = re.compile(r"(?<!Rs)(?<!No)(?<!vs)(?<!\bp)[.!?](?=\s+[A-Z]|\s*$)")

    def find_cut(text: str):
        ends = [m.end() for m in pat.finditer(text)]
        return ends[max_sentences - 1] if len(ends) >= max_sentences else None

    return find_cut


TAG_RE = re.compile(r"\[(\d+)\]\s*")


def _meta_for(top: dict, slugs: list[str], last_scheme: str | None) -> dict:
    is_pdf = top["url"].endswith(".pdf")
    citation = {"label": f"{top['title']}, p.{top['page']}" if is_pdf else top["title"],
                "url": top["url"] + (f"#page={top['page']}" if is_pdf else "")}
    scheme = top["scheme"] if top["scheme"] in config.SCHEME_BY_SLUG else (slugs[0] if slugs else last_scheme)
    snippet = top["text"][:320].rsplit(" ", 1)[0] + "…"
    return _event("answer", citation, top["as_of"], scheme, source="rag", snippet=snippet)


def _is_followup(question: str, last_scheme: str | None) -> bool:
    """Short elliptical question that leans on the previous scheme ("and the exit load?")."""
    return last_scheme in config.SCHEME_BY_SLUG and (bool(FOLLOWUP_RE.match(question)) or len(question.split()) <= 4)


def _general_hit(question: str) -> list[dict] | None:
    """Passages if the question is a general mutual-fund question that a regulator / AMFI / HDFC FAQ document answers
    (e.g. "What does the riskometer mean?", "What is a Direct Plan?"), else None."""
    chunks = retrieval.retrieve(question, schemes=None)
    if not chunks:
        return None
    top = chunks[0]
    if top["scheme"] != "all" or top["doc_type"] not in GENERAL_DOCS:
        return None
    if max(c["score"] for c in chunks[:3]) >= GENERAL_MIN_SCORE:
        return chunks
    if top["doc_type"] in REGULATOR_DOCS and top["score"] >= REGULATOR_MIN_SCORE:
        return chunks
    return None


def _rag(question: str, slugs: list[str], last_scheme: str | None, chunks: list[dict] | None = None) -> Iterator[dict]:
    chunks = chunks or retrieval.retrieve(question, schemes=slugs or None)
    if not chunks:
        yield from _no_result(question)
        return
    top = chunks[0]
    meta = _meta_for(top, slugs, last_scheme)

    # 1) peek at the first tokens: catch NOT_FOUND and read which passage [n] supports the answer
    try:
        gen = generation.stream_llm(question, chunks)
        head = ""
        for piece in gen:
            head += piece
            h = head.lstrip()
            if TAG_RE.match(h) or len(h) >= 10 or (h and not h.startswith("[") and not generation.NOT_FOUND.startswith(h)):
                break
    except generation.MissingKeyError:
        log.warning("GROQ_API_KEY not set: extractive fallback")
        yield from _extractive(meta, top, question)
        return
    except Exception as e:  # network / API failure
        log.warning("LLM call failed (%s): extractive fallback", type(e).__name__)
        yield from _extractive(meta, top, question)
        return

    if not head.strip() or generation.NOT_FOUND in head:
        yield from _no_result(question)
        return
    tag = TAG_RE.match(head.lstrip())
    if tag:
        n = int(tag.group(1)) - 1
        if 0 <= n < len(chunks):
            top = chunks[n]
            meta = _meta_for(top, slugs, last_scheme)
        head = head.lstrip()[tag.end():]
    buffered = [head] if head else []

    # 2) stream the answer, stopping after MAX_ANSWER_SENTENCES
    yield meta
    cut = _sentence_cutter(config.MAX_ANSWER_SENTENCES)
    full, emitted = "", 0
    try:
        for piece in itertools.chain(buffered, gen):
            if not full:
                piece = piece.lstrip()
                if not piece:
                    continue
            full += piece
            c = cut(full)
            if c is not None:
                yield {"event": "delta", "text": full[emitted:c]}
                break
            yield {"event": "delta", "text": piece}
            emitted += len(piece)
    except Exception as e:
        log.warning("LLM stream interrupted (%s)", type(e).__name__)
    yield {"event": "done"}


def _extractive(meta: dict, top: dict, question: str = "") -> Iterator[dict]:
    """LLM unavailable: show the retrieved passage only if it is a confident match."""
    if top["score"] < 0.55:
        yield from _no_result(question)
        return
    yield from _single(meta, top["text"][:240].rsplit(" ", 1)[0] + "…")


def stream(question: str, last_scheme: str | None = None) -> Iterator[dict]:
    question = (question or "").strip()
    if not question:
        yield from _single(_event("no_result"), "Please type a question.")
        return

    greeted, rest = smalltalk.strip_greeting(question)
    if greeted and rest:                      # "hi, what is the exit load of mid cap?" -> just answer the question
        question = rest
    chat = smalltalk.match(question)
    if chat and not guardrails.detect_pii(question):
        yield from _canned(chat)              # hi / thanks / who are you / what can you do ...
        return

    blocked = guardrails.check(question)
    if blocked:
        meta = _event(blocked["type"], blocked["citation"])
        yield from _single(meta, blocked["answer"])
        return

    slugs = retrieval.detect_schemes(question)
    keys = _fact_keys(question)

    if not slugs and not keys and not smalltalk.on_topic(question) and not _is_followup(question, last_scheme):
        chunks = retrieval.retrieve(question, schemes=None)      # nothing about funds in it: skip the LLM unless a passage really matches
        if not chunks or chunks[0]["score"] < OFF_TOPIC_MAX_SCORE:
            yield from _canned(smalltalk.off_topic_reply())
            return

    if not slugs and (keys or GENERIC_SCHEME_WORDS.search(question)):
        if not _is_followup(question, last_scheme):
            general = _general_hit(question)
            if general:                                 # "What is a Direct Plan?": no scheme needed
                yield from _rag(question, [], last_scheme, general)
                return
        if last_scheme in config.SCHEME_BY_SLUG:   # follow-up: "and the exit load?"
            slugs = [last_scheme]
        else:
            yield from _clarify(question)
            return

    if keys and slugs and not COMPONENT_RE.search(question):
        instant = _instant(keys, slugs)
        if instant is not None:
            yield from instant
            return

    yield from _rag(question, slugs, last_scheme)


def answer(question: str, last_scheme: str | None = None) -> dict:
    """Non-streaming helper: collapse the event stream into one response dict."""
    meta, text = {}, ""
    for ev in stream(question, last_scheme):
        if ev["event"] == "meta":
            meta = {k: v for k, v in ev.items() if k != "event"}
        elif ev["event"] == "delta":
            text += ev["text"]
    meta["answer"] = generation.clean_output(text)
    return meta
