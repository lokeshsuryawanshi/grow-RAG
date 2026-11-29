"""Phase 1: Loading.

Fetches ONLY the URLs listed in config.SOURCES (no link following), extracts the
page's embedded data plus visible text, cleans it, and saves one JSON per page.

Output document schema (data/raw/<slug>.json):
    {url, scheme, category, fetched_at, text}
where `text` = a "Key facts" section (from the page's embedded JSON) followed by
a "Page content" section (visible text with site nav/footer removed).
"""
from __future__ import annotations

import json
import re
from datetime import date

import requests
from bs4 import BeautifulSoup

import config

class DisallowedURLError(ValueError):
    pass


def fetch_html(url: str) -> str:
    """Fetch one page. Refuses any URL outside the PRD allowlist."""
    if url not in config.ALLOWED_URLS:
        raise DisallowedURLError(f"URL not in allowlist: {url}")
    resp = requests.get(
        url, headers={"User-Agent": config.USER_AGENT}, timeout=config.REQUEST_TIMEOUT
    )
    resp.raise_for_status()
    return resp.text


def _next_data(soup: BeautifulSoup) -> dict:
    tag = soup.find("script", id="__NEXT_DATA__")
    if not tag or not tag.string:
        return {}
    try:
        return json.loads(tag.string).get("props", {}).get("pageProps", {})
    except json.JSONDecodeError:
        return {}


def _html_to_text(html: str) -> str:
    return BeautifulSoup(html or "", "html.parser").get_text(" ", strip=True)


def _clean(text: str) -> str:
    text = text.replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n", text)
    return text.strip()


def _fmt(v) -> str | None:
    if v is None or v == "":
        return None
    return str(v).strip()


def _lock_in(li: dict | None) -> str:
    li = li or {}
    parts = [
        f"{li[k]} {k[:-1] if li[k] == 1 else k}"
        for k in ("years", "months", "days")
        if li.get(k)
    ]
    return ", ".join(parts) if parts else "No lock-in period"


def scheme_facts(d: dict) -> list[str]:
    """Curated factual lines for a scheme page. Return/performance figures are
    deliberately excluded (PRD: no performance claims)."""
    risk = (d.get("return_stats") or [{}])[0].get("risk") or d.get("nfo_risk")
    rows = [
        ("Scheme name", d.get("scheme_name")),
        ("Fund house", d.get("fund_house")),
        ("Category", " / ".join(x for x in (d.get("category"), d.get("sub_category")) if x)),
        ("Plan type", d.get("plan_type")),
        ("Scheme type", d.get("scheme_type")),
        ("Expense ratio", f"{d['expense_ratio']}%" if d.get("expense_ratio") else None),
        ("Exit load", d.get("exit_load")),
        ("Minimum SIP investment", f"Rs {d['min_sip_investment']}" if d.get("min_sip_investment") else None),
        ("Minimum lumpsum investment", f"Rs {d['min_investment_amount']}" if d.get("min_investment_amount") else None),
        ("Minimum additional investment", f"Rs {d['mini_additional_investment']}" if d.get("mini_additional_investment") else None),
        ("Lock-in period", _lock_in(d.get("lock_in"))),
        ("Riskometer (risk level)", risk),
        ("Benchmark", d.get("benchmark_name") or d.get("benchmark")),
        ("Launch date", d.get("launch_date")),
        ("Fund size (AUM)", f"Rs {d['aum']} crore" if d.get("aum") else None),
        ("NAV", f"Rs {d['nav']} as on {d.get('nav_date')}" if d.get("nav") else None),
        ("Stamp duty", d.get("stamp_duty")),
        ("ISIN", d.get("isin")),
        ("Registrar", (d.get("rta_details") or {}).get("rta_name")),
        ("Objective", d.get("description")),
    ]
    return [f"{k}: {_fmt(v)}" for k, v in rows if _fmt(v)]


def amc_facts(page_props: dict) -> list[str]:
    """Factual lines for the AMC overview page."""
    blocks = page_props.get("amcMainPageData") or []
    info, desc = {}, []
    for b in blocks:
        if isinstance(b, dict) and "key_information" in b:
            info = b.get("key_information") or {}
            for c in b.get("contentList") or []:
                desc.append(f"{c.get('title', '')}: {_html_to_text(c.get('content', ''))}".strip(": "))
    labels = {
        "fund_house": "Fund house",
        "asset_management_company": "Asset management company",
        "amc_incorporation_date": "AMC incorporation date",
        "sponsor_name": "Sponsor",
        "trustee_organisation": "Trustee",
        "managing_director": "Managing director",
        "chief_investment_officer": "Chief investment officer",
        "compliance_officer": "Compliance officer",
        "investor_service_officer": "Investor service officer",
        "website": "Website",
        "registered_address": "Registered address",
        "customer_care_number": "Customer care",
        "aum": "AUM",
    }
    lines = []
    for k, v in info.items():
        if isinstance(v, list):
            v = ", ".join(map(str, v))
        label = labels.get(k, k.replace("_", " ").capitalize())
        if _fmt(v):
            lines.append(f"{label}: {_fmt(v)}")
    return lines + desc


def _find(lines: list[str], pred, start: int = 0) -> int:
    for i in range(start, len(lines)):
        if pred(lines[i]):
            return i
    return -1


def trim_body(lines: list[str], category: str) -> list[str]:
    """Drop Groww's global menu/footer and performance blocks from visible text.

    Scheme pages: start at the NAV line; remove the return-calculator block
    (up to the holdings table); stop at the breadcrumb.
    AMC page: keep the AMC summary only (up to the 84-fund table, which is
    performance-heavy and outside the 4-scheme scope).
    """
    if category == "AMC":
        a = _find(lines, lambda l: l == "No of Schemes")
        b = _find(lines, lambda l: l.startswith("List of HDFC Mutual Fund"))
        start = max(a - 2, 0) if a >= 0 else 0
        return lines[start : b if b > 0 else len(lines)]

    a = _find(lines, lambda l: l.startswith("NAV:"))
    lines = lines[a:] if a >= 0 else lines
    rc = _find(lines, lambda l: l == "Return calculator")
    ho = _find(lines, lambda l: l.startswith("Holdings ("))
    if rc >= 0 and ho > rc:
        lines = lines[:rc] + lines[ho:]
    # drop the returns & rankings block (first "Understand terms" up to the second)
    u1 = _find(lines, lambda l: l == "Understand terms")
    u2 = _find(lines, lambda l: l == "Understand terms", u1 + 1) if u1 >= 0 else -1
    if u1 >= 0 and u2 > u1:
        lines = lines[:u1] + lines[u2:]
    bc = _find(lines, lambda l: l == "Home")
    if bc > 0:
        lines = lines[:bc]
    return lines


def visible_text(soup: BeautifulSoup, category: str) -> str:
    """Visible page text with scripts, menus, footer and performance blocks removed."""
    for t in soup(["script", "style", "noscript", "svg", "header", "nav", "footer"]):
        t.decompose()
    lines = _clean(soup.get_text("\n", strip=True)).split("\n")
    lines = trim_body(lines, category)
    lines = [l for l in lines if l and "[email" not in l]  # Cloudflare-obfuscated emails
    return "\n".join(lines).strip()


def load_source(src: dict) -> dict:
    html = fetch_html(src["url"])
    soup = BeautifulSoup(html, "html.parser")
    props = _next_data(soup)

    if src["category"] == "AMC":
        facts = amc_facts(props)
    else:
        facts = scheme_facts(props.get("mfServerSideData") or {})

    body = visible_text(soup, src["category"])
    parts = []
    if facts:
        parts.append("## Key facts\n" + "\n".join(facts))
    if body:
        parts.append("## Page content\n" + body)
    text = "\n\n".join(parts)

    return {
        "url": src["url"],
        "scheme": src["scheme"],
        "category": src["category"],
        "fetched_at": date.today().isoformat(),
        "text": text,
    }


def save_document(src: dict, doc: dict) -> str:
    config.RAW_DIR.mkdir(parents=True, exist_ok=True)
    path = config.RAW_DIR / f"{src['slug']}.json"
    path.write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
    return str(path)


def load_all() -> list[dict]:
    docs = []
    for src in config.SOURCES:
        doc = load_source(src)
        save_document(src, doc)
        docs.append(doc)
    return docs
