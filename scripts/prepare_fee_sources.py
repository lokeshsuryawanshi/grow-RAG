"""Milestone 5: turn the saved official fee pages in sources/fees/raw/ into clean text + a manifest.

    .venv/bin/python scripts/prepare_fee_sources.py [--checked 2026-12-23]

The raw files are fetched by hand from the URLs in SOURCES below (or re-fetch them with --fetch). "Checked" is the day
the page was read, because these pages carry no "last updated" date of their own; it becomes "Last checked:" in the
fee explainer.
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import config  # noqa: E402

RAW = ROOT / "sources" / "fees" / "raw"
TEXT = ROOT / "sources" / "fees" / "text"
MANIFEST = ROOT / "sources" / "fees" / "manifest.csv"

G = "https://groww.in/help/"
SOURCES = [
    # id, title, publisher, kind, canonical URL shown to users, raw file
    ("groww-help-charges-in-report", "Groww Help: What are the different charges mentioned in the report?", "Groww", "Help article",
     G + "stocks,-f&o,-ipo-&-mtf/discoverable/what-are-the-different-charges-mentioned-in-the-report", "groww-help-charges-in-report.html"),
    ("groww-help-how-much-stocks", "Groww Help: How much does Groww charge for stocks?", "Groww", "Help article",
     G + "stocks,-f&o,-ipo-&-mtf/sx-demat-account/how-much-does-groww-charge-for-stocks-1", "groww-help-how-much-stocks.html"),
    ("groww-help-apart-from-brokerage", "Groww Help: Apart from brokerage, what fees am I charged?", "Groww", "Help article",
     G + "payments-&-withdrawals/payments-charges/apart-from-brokerage--what-fees-am-i-charged--93", "groww-help-apart-from-brokerage.html"),
    ("groww-pricing", "Groww: Brokerage Charges & Pricing (penalties and other charges)", "Groww", "Pricing page",
     "https://groww.in/pricing", "groww-pricing.html"),
    ("cdsl-dp-tariff", "CDSL: Fees and charges levied by CDSL to Depository Participants (tariff)", "CDSL", "Depository tariff",
     "https://www.cdslindia.com/downloads/DP/HowToBecomeaDP/CDSL-DP-Tariff-structure-2025.pdf", "cdsl-dp-tariff-2025.pdf"),
    ("sebi-true-to-label", "SEBI circular: Charges levied by Market Infrastructure Institutions - True to Label (1 Jul 2024)", "SEBI", "Regulator circular",
     "https://www.sebi.gov.in/legal/circulars/jul-2024/charges-levied-by-market-infrastructure-institutions-true-to-label_84506.html", "sebi-true-to-label.pdf"),
]


def _visible(html: str) -> str:
    from bs4 import BeautifulSoup

    s = BeautifulSoup(html, "html.parser")
    for t in s(["script", "style", "noscript", "svg", "nav", "footer", "header"]):
        t.decompose()
    return re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n", s.get_text("\n"))).strip()


def _pdf(path: Path) -> str:
    from pypdf import PdfReader

    return re.sub(r"[ \t]+", " ", "\n".join(p.extract_text() or "" for p in PdfReader(str(path)).pages)).strip()


def _between(text: str, start: str, end: str | None = None) -> str:
    a = text.find(start)
    if a < 0:
        raise SystemExit(f"expected text not found: {start[:40]!r}")
    b = text.find(end, a) if end else -1
    return text[a:b if b > 0 else None].strip()


def extract(sid: str, path: Path) -> str:
    if path.suffix == ".pdf":
        text = _pdf(path)
        # Keep only the official paragraphs that matter for the fee explainer (verbatim, nothing reworded).
        if sid == "cdsl-dp-tariff":
            head = re.search(r"Various fees/ charges levied by CDSL to DPs\s*\n\s*With effect from October 01, 2024", text)
            start = head.start() if head else text.find("With effect from October 01, 2024")
            return _between(text[start:], "Various fees/ charges levied by CDSL to DPs" if head else "With effect from October 01, 2024", "Rs. 0.25 per debit transaction") + "\n" + \
                   re.search(r"Rs\. 0\.25 per debit transaction[^\n]*(?:\n[^\n]*){0,2}", text).group(0).split("\n\n")[0]
        if sid == "sebi-true-to-label":
            return "SEBI circular SEBI/HO/MRD/TPD-1/P/CIR/2024/92, July 01, 2024: Charges levied by Market Infrastructure Institutions - True to Label\n" + \
                   _between(text, "5. In view of the aforesaid", "c. To begin with")
        return text
    text = _visible(path.read_text(encoding="utf-8", errors="ignore"))
    if sid == "groww-pricing":
        # The delivery / intraday rate table flattens into an ambiguous column mix, so only the clearly labelled
        # sections are kept: penalties, pledge, GST, MTF, other charges.
        a, b = text.find("Penalties"), text.find("Groww Invest Tech")
        return text[a:b].strip()
    if sid.startswith("groww-help"):
        # help article: from the heading (repeated after the page chrome) to the "Was the answer helpful?" marker
        lines = text.split("\n")
        title = lines[0].split(" | ")[0].strip()
        start = next((i for i, l in enumerate(lines[1:], 1) if l.strip() == title), 0)
        body = "\n".join(lines[start:])
        end = body.find("Was the answer helpful?")
        body = (body[:end] if end > 0 else body[:4000]).strip()
        # Groww's help article and its pricing page give different exchange-charge rates (NSE 0.00297% vs 0.00307%, BSE
        # 0.00375% vs 0.00345%), so those lines are left out: the explainer states no exchange rate. See sources/fees/NOTES.md.
        return "\n".join(l for l in body.split("\n") if not l.startswith("Exchange Transaction Charges"))
    return text


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--checked", default=date.today().isoformat())
    args = ap.parse_args()
    TEXT.mkdir(parents=True, exist_ok=True)
    rows = []
    for sid, title, pub, kind, url, raw in SOURCES:
        p = RAW / raw
        if not p.exists():
            print("missing raw file:", p)
            continue
        txt = extract(sid, p)
        (TEXT / f"{sid}.txt").write_text(txt, encoding="utf-8")
        rows.append({"id": sid, "title": title, "publisher": pub, "doc_type": kind, "url": url, "checked": args.checked,
                     "file": f"text/{sid}.txt", "chars": len(txt)})
        print(f"{sid:34s} {len(txt):6d} chars")
    with open(MANIFEST, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print("wrote", MANIFEST)


if __name__ == "__main__":
    main()
