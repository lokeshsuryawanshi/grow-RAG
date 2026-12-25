"""Milestone 5 workflow: reviews CSV -> themes + fee confusion -> weekly pulse + fee explainer -> approval-ready actions.

    from pulse import pipeline
    result = pipeline.run()          # writes data/pulse/latest.json and returns the same dict

Nothing here sends or saves anything outside the repo; the two outward actions live in pulse/actions.py and only run
after an explicit approval.
"""
from __future__ import annotations

import json
import logging
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

import config
from pulse import fee as feemod, feesources, llm, quotes, reviews as rv, themes as th, writer

log = logging.getLogger("pulse")
OUT_FILE = config.DATA_DIR / "pulse" / "latest.json"
PRODUCT = "Groww"
TOP_N = 3
RECENT_DAYS = 14


def _trend(recent: int, earlier: int, recent_total: int, earlier_total: int) -> tuple[str, float, float]:
    r = recent / recent_total if recent_total else 0.0
    e = earlier / earlier_total if earlier_total else 0.0
    if recent >= 8 and e and r >= 1.25 * e:
        return "up", r, e
    if earlier >= 8 and e and r <= 0.8 * e:
        return "down", r, e
    return "steady", r, e


def _faq_passages(query: str) -> list[dict]:
    """Mutual fund fees (exit load etc.) are answered from the HDFC FAQ index the assistant already has."""
    from rag import retrieval

    return [{"id": i, "source_id": c["doc_id"], "text": c["text"], "title": c["title"], "url": c["url"], "checked": c["as_of"], "publisher": "HDFC Mutual Fund"}
            for i, c in enumerate(retrieval.retrieve(query, k=6))]


def build_email(date_iso: str, pulse_text: str, explainer: dict) -> dict:
    subject = f"Weekly Product Pulse + Customer Clarification \u2014 {date_iso}"
    snippet = "\n".join(f"- {b}" for b in explainer["bullets"])
    links = "\n".join(f"  {l['label']}: {l['url']}" for l in explainer["links"])
    body = (f"Hi team,\n\nHere is this week's product pulse and a reusable explanation for support.\n\n"
            f"=== WEEKLY PRODUCT PULSE ===\n{pulse_text}\n\n"
            f"=== CUSTOMER CLARIFICATION (reusable support snippet) ===\n{explainer['title']}\n{snippet}\n\n"
            f"Official sources:\n{links}\nLast checked: {explainer['last_checked']}\n\n"
            "This is a draft. It has not been sent.\n")
    return {"subject": subject, "body": body}


def build_record(date_iso: str, top: list[dict], pulse_text: str, fee: dict, explainer: dict) -> dict:
    """The entry that is appended to the notes document: exactly the fields the assignment lists."""
    return {
        "date": date_iso,
        "top_themes": [f"{t['label']} ({t['share_pct']}% of low-rated reviews)" for t in top],
        "weekly_pulse": pulse_text,
        "identified_fee_issue": f"{fee['name']}: {fee['summary']}",
        "explanation_bullets": explainer["bullets"],
        "source_links": [l["url"] for l in explainer["links"]],
    }


def run(csv_path: Path = rv.REVIEWS_CSV, today: date | None = None, use_llm: bool = True, write: bool = True) -> dict:
    today = today or date.today()
    llm.reset()
    llm.DISABLED = not use_llm
    fallbacks: list[str] = []

    loaded = rv.load(csv_path)
    if not loaded:
        raise SystemExit(f"no reviews in {csv_path}")
    dates = sorted(r.date for r in loaded)
    end, start = date.fromisoformat(dates[-1]), date.fromisoformat(dates[0])
    weeks = max(1, round(((end - start).days + 1) / 7))
    cut = (end - timedelta(days=RECENT_DAYS - 1)).isoformat()

    # ---- Step 1: review intelligence
    usable = rv.usable(loaded)
    english = rv.english_only(usable)
    issues = rv.issues(english)
    X = th.embed_reviews(issues)
    labels, C, fit_info = th.fit(X)
    found = th.describe(issues, X, labels, C)
    recent_total = sum(1 for r in issues if r.date >= cut)
    earlier_total = len(issues) - recent_total
    theme_dicts = []
    for t in found:
        recent = sum(1 for i in t.review_idx if issues[i].date >= cut)
        trend, rs, es = _trend(recent, t.size - recent, recent_total, earlier_total)
        theme_dicts.append({"id": t.id, "size": t.size, "share_pct": round(100 * t.size / len(issues)), "avg_rating": round(t.avg_rating, 2),
                            "terms": t.terms, "trend": trend, "recent_share_pct": round(100 * rs), "earlier_share_pct": round(100 * es),
                            "recent_count": recent, "label": "", "description": ""})
    samples = {t.id: [issues[i].text for i in t.nearest[:12] if rv.word_count(issues[i].text) >= 5] for t in found}
    writer.name_themes(theme_dicts, samples, fallbacks)
    for rank, t in enumerate(theme_dicts, 1):
        t["rank"] = rank
    top = theme_dicts[:TOP_N]

    # one verbatim quote per top theme: the model picks which candidate best illustrates the theme, the code supplies the text
    cands = {t["id"]: quotes.pick(issues, obj.nearest[:80], n=10) for t, obj in zip(top, found)}
    choice = writer.choose_quotes(top, cands, fallbacks)
    taken: set[str] = set()
    theme_quotes = []
    for t in top:
        order = [choice[t["id"]]] + [i for i in range(len(cands[t["id"]])) if i != choice[t["id"]]]
        for i in order:
            if i < len(cands[t["id"]]) and cands[t["id"]][i]["id"] not in taken:
                q = cands[t["id"]][i]
                taken.add(q["id"])
                theme_quotes.append({**q, "theme": t["label"]})
                break

    # weekly issue counts per theme, oldest week first (for the chart)
    weekly = []
    for w in range(weeks):
        hi, lo = end - timedelta(days=7 * w), end - timedelta(days=7 * w + 6)
        row = {"week_end": hi.isoformat(), "total": 0}
        for t, obj in zip(theme_dicts, found):
            row[str(t["id"])] = sum(1 for i in obj.review_idx if lo.isoformat() <= issues[i].date <= hi.isoformat())
            row["total"] += row[str(t["id"])]
        weekly.append(row)
    weekly.reverse()

    # fee confusion: scan every review with 3+ words in Latin script (Hinglish included: the match is on keywords)
    pool = [r for r in loaded if rv.word_count(r.text) >= 3 and rv.is_english_like(r.text)]
    fee = feemod.detect(pool, recent_since=cut)
    fee["summary"] = writer.summarise_fee_issue(fee, fallbacks)
    ev = fee.pop("evidence")

    # ---- Step 3: fee explainer from official passages only
    passages = _faq_passages(fee["query"]) if fee["faq"] else feesources.retrieve(fee["query"], k=9)
    explainer = writer.write_explainer(fee, passages, today.isoformat(), fallbacks)

    # ---- Step 2: weekly pulse
    ctx = {"week_end": end.isoformat(), "issue_reviews": len(issues), "weeks": weeks, "themes": top, "quotes": theme_quotes,
           "fee": {**fee, "evidence": ev}}
    pulse_text, parts = writer.write_pulse(ctx, fallbacks)

    # integrity checks: every quote is a real excerpt, and the limits hold
    assert all(quotes.is_verbatim(q["text"], loaded) for q in theme_quotes + fee["quotes"]), "a quote is not in the CSV"
    assert writer.count_words(pulse_text) <= writer.MAX_PULSE_WORDS and len(explainer["bullets"]) <= writer.MAX_BULLETS

    date_iso = today.isoformat()
    result = {
        "meta": {
            "product": PRODUCT, "generated": date_iso, "source": "Google Play public reviews (com.nextbillion.groww)",
            "window": {"start": start.isoformat(), "end": end.isoformat(), "weeks": weeks},
            "counts": {"loaded": len(loaded), "analysed": len(english), "issue_reviews": len(issues),
                       "hinglish_excluded": len(usable) - len(english), "too_short_or_other_script": len(loaded) - len(usable),
                       "fee_scan": len(pool)},
            "ratings": dict(sorted(Counter(r.rating for r in loaded).items())),
            "clustering": fit_info, "llm": llm.generation.model_name() if use_llm else None,
            "used_templates_for": fallbacks,
        },
        "themes": theme_dicts, "top_themes": [t["id"] for t in top], "quotes": theme_quotes, "weekly": weekly,
        "fee_issue": {k: v for k, v in fee.items() if k not in ("query", "faq")},
        "pulse": {"text": pulse_text, "words": writer.count_words(pulse_text), "parts": parts},
        "explainer": explainer,
        "record": build_record(date_iso, top, pulse_text, fee, explainer),
        "email": build_email(date_iso, pulse_text, explainer),
    }
    llm.DISABLED = False
    if write:
        OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
        OUT_FILE.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


def latest() -> dict:
    """The last result written by `run` (what the web page shows)."""
    return json.loads(OUT_FILE.read_text(encoding="utf-8"))
