"""Phase 1: Loading.

Reads the official documents listed in sources/manifest.csv (HDFC KIM/SID/Fund Facts/
factsheet PDFs and HDFC web pages saved as PDF), extracts text page by page, strips
site chrome, and saves one JSON per document to data/raw/.

Only documents marked ingest=yes in the manifest are loaded: the manifest is the
allowlist of sources (and doubles as the public source list).

Output (data/raw/<id>.json):
    {id, title, scheme, doc_type, url, as_of, pages: [{page, text}]}
`page` is the real PDF page number so citations can deep-link to #page=N.
"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path

from pypdf import PdfReader

import config

# Live-ticker fragments such as "HDFC Flexi Cap Fund 5Y : 15.51%" injected by the website
TICKER_RE = re.compile(r"(?:HDFC\s+[A-Za-z&\- ]{3,40}?\s+)?(?:Fund\s+)?\d{1,2}Y\s*:\s*-?[\d.]+%")
WEB_FOOTER_MARKER = "OUR VISION"
WEB_JUNK = ("Ask Me", "INVEST NOW", "Search", "Skip to Content")


def read_manifest() -> list[dict]:
    with open(config.MANIFEST, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def clean_page(text: str, doc_type: str) -> str:
    text = text.replace("\xa0", " ").replace("\x00", "")
    if doc_type in ("Scheme page", "FAQ page", "Service page", "Disclosure page"):
        i = text.find(WEB_FOOTER_MARKER)
        if i > 0:
            text = text[:i]
    text = TICKER_RE.sub(" ", text)
    lines = [l.strip() for l in text.split("\n")]
    lines = [l for l in lines if l and l not in WEB_JUNK]
    return re.sub(r"[ \t]+", " ", "\n".join(lines)).strip()


def load_document(row: dict) -> dict:
    path = config.SOURCES_DIR / row["file"]
    reader = PdfReader(str(path))
    keep = None
    if row["id"] == "factsheet-oct-2026":  # 136 pages for every HDFC scheme: keep ours only
        keep = {p for s in config.SCHEMES for p in s["factsheet_pages"]}
    pages = []
    for i, page in enumerate(reader.pages, start=1):
        if keep is not None and i not in keep:
            continue
        text = clean_page(page.extract_text() or "", row["doc_type"])
        if len(text) > 40:
            pages.append({"page": i, "text": text})
    return {
        "id": row["id"], "title": row["title"], "scheme": row["scheme"], "doc_type": row["doc_type"],
        "url": row["url"], "as_of": row["as_of"], "pages": pages,
    }


def save_document(doc: dict) -> Path:
    config.RAW_DIR.mkdir(parents=True, exist_ok=True)
    path = config.RAW_DIR / f"{doc['id']}.json"
    path.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    return path


def load_all() -> list[dict]:
    docs = []
    for row in read_manifest():
        if row["ingest"].strip().lower() != "yes":
            continue
        doc = load_document(row)
        save_document(doc)
        docs.append(doc)
    return docs
