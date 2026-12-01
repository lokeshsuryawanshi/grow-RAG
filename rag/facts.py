"""Key-facts store for the instant-answer path.

Facts (expense ratio, exit load, minimum SIP, lock-in, riskometer, benchmark) are
extracted from the official scheme pages / Fund Facts with regexes and stored in
data/facts.json together with their source. NAV and AUM are intentionally NOT
stored: they change daily and a snapshot would go stale.
"""
from __future__ import annotations

import json
import re

import config


def _text(doc_id: str) -> tuple[str, dict]:
    doc = json.loads((config.RAW_DIR / f"{doc_id}.json").read_text(encoding="utf-8"))
    return re.sub(r"\s+", " ", " ".join(p["text"] for p in doc["pages"])), doc


def _page_of(doc: dict, needle: str) -> int:
    for p in doc["pages"]:
        if needle in re.sub(r"\s+", " ", p["text"]):
            return p["page"]
    return 1


def _fact(value: str, doc: dict, page: int | None = None, deep_link: bool = False) -> dict:
    url = doc["url"] + (f"#page={page}" if deep_link and page else "")
    return {"value": value, "source": doc["title"], "url": url, "as_of": doc["as_of"]}


def extract_scheme(slug: str) -> dict:
    page_txt, page_doc = _text(f"{slug}-page")
    ff_txt, ff_doc = _text(f"{slug}-factsheet")
    facts: dict[str, dict] = {}

    def grab(pattern: str, txt: str = page_txt) -> str:
        m = re.search(pattern, txt)
        if not m:
            raise ValueError(f"{slug}: pattern not found: {pattern}")
        return m.group(1).strip()

    facts["expense_ratio"] = _fact(grab(r"\bTER\s+([\d.]+)"), page_doc)
    facts["min_sip"] = _fact(grab(r"Min SIP\s+₹\s*([\d,]+)").replace(",", ""), page_doc)
    facts["riskometer"] = _fact(grab(r"Riskometer\s+((?:Very |Moderately |Low to )?(?:High|Low|Moderate))"), page_doc)
    lock = grab(r"Lock in\s+(NA|\d+\s+years?)")
    facts["lock_in"] = _fact("none" if lock == "NA" else lock, page_doc)

    if re.search(r"Exit Load\s+NIL", page_txt, re.I):
        exit_val = "Nil (no exit load is charged)"
    else:
        pct = grab(r"Exit Load of ([\d.]+)%")
        per = grab(r"Exit Load of [\d.]+% is payable if Units are redeemed\s*/?\s*switched-?\s*out within (\d+ years?)")
        exit_val = f"{float(pct):g}% if units are redeemed or switched out within {per} of allotment, and nil after that"
    facts["exit_load"] = _fact(exit_val, page_doc)
    entry = grab(r"Entry Load\s+(NA|Nil|[\d.]+%)")
    facts["entry_load"] = _fact("none" if entry.upper() in ("NA", "NIL") else entry, page_doc)

    bench = grab(r"Benchmark\s+(.+?)\s+Investment Plans", ff_txt)
    mgr = grab(r"Fund Manager\*?\s+(.+?)\s+Inception Date", ff_txt)
    facts["fund_manager"] = _fact(mgr, ff_doc, _page_of(ff_doc, "Fund Manager"), deep_link=True)
    facts["benchmark"] = _fact(bench, ff_doc, _page_of(ff_doc, "Benchmark"), deep_link=True)
    return facts


def build() -> dict:
    out = {s["slug"]: extract_scheme(s["slug"]) for s in config.SCHEMES}
    config.FACTS_FILE.parent.mkdir(parents=True, exist_ok=True)
    config.FACTS_FILE.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    return out


def load() -> dict:
    return json.loads(config.FACTS_FILE.read_text(encoding="utf-8"))


TEMPLATES = {
    "expense_ratio": "The expense ratio (TER) of {name} Direct Plan is {v}% per annum.",
    "exit_load": "The exit load for {name} is {v}.",
    "fund_manager": "The fund manager(s) of {name}: {v}.",
    "min_sip": "The minimum SIP amount for {name} is ₹{v}.",
    "riskometer": "The riskometer level of {name} is {v}.",
    "benchmark": "The benchmark of {name} is {v}.",
}


def render(key: str, name: str, fact: dict) -> str:
    if key == "entry_load":
        v = fact["value"]
        return f"{name} has no entry load." if v == "none" else f"The entry load of {name} is {v}."
    if key == "lock_in":
        v = fact["value"]
        return f"{name} has no lock-in period." if v == "none" else f"{name} has a lock-in period of {v}."
    return TEMPLATES[key].format(name=name, v=fact["value"])
