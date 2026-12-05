"""Phase 1: Loading.

Reads the official documents listed in sources/manifest.csv (HDFC KIM/SID/Fund Facts/
factsheet PDFs and HDFC web pages saved as PDF), extracts text page by page, strips
site chrome, and saves one JSON per document to data/raw/.

Only documents marked ingest=yes in the manifest are loaded: the manifest is the
allowlist of sources (and doubles as the public source list).

Supported files:
  * .pdf: text layer via pypdf. Pages with no text layer (scanned documents) are read with
    Tesseract OCR (build-time only, needs Pillow and the `tesseract` binary). An optional
    manifest column `pages` ("1-4;11-13") keeps only those pages.
  * .txt: blocks separated by a blank line, each block becoming one "page" (so FAQ answers
    stay together). A block may start with `@scheme=<slug>` and/or `@url=<url>` lines to
    override the scheme or citation URL for just that block. Lines starting with # are comments.
    scripts/prepare_sources.py produces these from saved HTML pages and the TER spreadsheet.

Output (data/raw/<id>.json):
    {id, title, scheme, doc_type, url, as_of, pages: [{page, text}]}
`page` is the real PDF page number so citations can deep-link to #page=N.
"""
from __future__ import annotations

import csv
import json
import re
import shutil
import subprocess
import tempfile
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


def parse_page_spec(spec: str) -> set[int] | None:
    """"1-4;11-13" -> {1,2,3,4,11,12,13}; blank -> None (keep all pages)."""
    spec = (spec or "").strip()
    if not spec:
        return None
    pages: set[int] = set()
    for part in re.split(r"[;,]", spec):
        a, _, b = part.strip().partition("-")
        pages.update(range(int(a), int(b or a) + 1))
    return pages


OCR_HEADER = "Securities and Exchange Board"


def ocr_page(page) -> str:
    """OCR a scanned PDF page (one embedded image). Build-time only."""
    if not shutil.which("tesseract"):
        raise RuntimeError("page has no text layer and `tesseract` is not installed")
    with tempfile.TemporaryDirectory() as tmp:
        png = Path(tmp) / "page.png"
        page.images[0].image.convert("L").save(png)
        out = subprocess.run(["tesseract", str(png), "stdout", "-l", "eng", "--psm", "6"],
                             capture_output=True, text=True, check=True).stdout
    lines = out.split("\n")
    for i, l in enumerate(lines):  # drop the garbled letterhead above the SEBI header line
        if OCR_HEADER in l:
            lines = lines[i + 1:]
            break
    keep = []
    for l in lines:
        l = l.strip().replace("SEBI/HO/MD/", "SEBI/HO/IMD/")  # OCR drops the "I" in the circular number
        if re.fullmatch(r"Page \d+ of \d+", l) or "|" in l or len(re.findall(r"[A-Za-z]", l)) < 3:
            continue  # page footer, table-grid debris, stray marks
        keep.append(l)
    return "\n".join(keep)


def load_pdf(row: dict) -> list[dict]:
    reader = PdfReader(str(config.SOURCES_DIR / row["file"]))
    keep = parse_page_spec(row.get("pages", ""))
    if keep is None and row["id"] == "factsheet-oct-2026":  # 136 pages for every HDFC scheme: keep ours only
        keep = {p for s in config.SCHEMES for p in s["factsheet_pages"]}
    pages = []
    for i, page in enumerate(reader.pages, start=1):
        if keep is not None and i not in keep:
            continue
        raw = page.extract_text() or ""
        if len(raw.strip()) < 40 and page.images:
            raw = ocr_page(page)
        text = clean_page(raw, row["doc_type"])
        if len(text) > 40:
            pages.append({"page": i, "text": text})
    return pages


def load_txt(row: dict) -> list[dict]:
    raw = (config.SOURCES_DIR / row["file"]).read_text(encoding="utf-8")
    pages = []
    for block in re.split(r"\n\s*\n", raw):
        lines = [l.rstrip() for l in block.split("\n") if not l.lstrip().startswith("#")]
        meta, body = {}, []
        for l in lines:
            m = re.match(r"@(scheme|url)=(\S+)\s*$", l.strip())
            if m and not body:
                meta[m.group(1)] = m.group(2)
            elif l.strip():
                body.append(l.strip())
        text = "\n".join(body)
        if len(text) > 40:
            pages.append({"page": len(pages) + 1, "text": text, **meta})
    return pages


def load_document(row: dict) -> dict:
    loader = load_txt if row["file"].lower().endswith(".txt") else load_pdf
    return {
        "id": row["id"], "title": row["title"], "scheme": row["scheme"], "doc_type": row["doc_type"],
        "url": row["url"], "as_of": row["as_of"], "pages": loader(row),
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
