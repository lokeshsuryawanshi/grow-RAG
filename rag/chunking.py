"""Phase 2: Chunking.

Strategy: page-aware sentence packing.
  * A chunk never crosses a PDF page, so every citation can deep-link to #page=N.
  * Page text is whitespace-normalised, split into sentences and packed up to
    CHUNK_MAX_CHARS with CHUNK_OVERLAP_CHARS of overlap.
  * Each chunk carries doc metadata (scheme, doc type, url, page, as_of) and a
    `ctext` field ("<scheme> | <doc type>: <text>") that is what we embed and index,
    so scheme-specific queries match.
  * Performance/return tables are dropped: the assistant must not make performance claims.
"""
from __future__ import annotations

import json
import re

import config

PERF_RE = re.compile(
    r"Scheme Returns|Benchmark Returns|Additional Benchmark|Value of Investment of Rs|"
    r"Returns \(%\)|Past performance may or may not|Compounded Annualized|CAGR",
    re.I,
)
NUM_RE = re.compile(r"\d+\.\d+")


def sentence_split(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?;:])\s+(?=[A-Z0-9(₹•●])", text) if s.strip()]


def pack(text: str) -> list[str]:
    if len(text) <= config.CHUNK_MAX_CHARS:
        return [text]
    chunks, cur = [], ""
    for s in sentence_split(text):
        while len(s) > config.CHUNK_MAX_CHARS:  # very long run (tables): hard split
            if cur:
                chunks.append(cur)
                cur = ""
            chunks.append(s[: config.CHUNK_MAX_CHARS])
            s = s[config.CHUNK_MAX_CHARS - config.CHUNK_OVERLAP_CHARS :]
        if cur and len(cur) + 1 + len(s) > config.CHUNK_MAX_CHARS:
            chunks.append(cur)
            tail = cur[-config.CHUNK_OVERLAP_CHARS :]
            cur = tail.split(" ", 1)[-1] + " " + s
        else:
            cur = f"{cur} {s}".strip()
    if cur:
        chunks.append(cur)
    return chunks


def is_performance(text: str) -> bool:
    if PERF_RE.search(text):
        return True
    return "return" in text.lower() and len(NUM_RE.findall(text)) > 18  # dense returns table


def scheme_for(doc: dict, page: int) -> str:
    """Scheme slug for a chunk. Factsheet pages map to their scheme; others use the doc's."""
    if doc["scheme"] != "all":
        return doc["scheme"]
    if doc["doc_type"] != "Monthly factsheet":  # only the multi-scheme factsheet is split by page number
        return "all"
    for s in config.SCHEMES:
        if page in s["factsheet_pages"]:
            return s["slug"]
    return "all"


def chunk_document(doc: dict) -> list[dict]:
    out: list[dict] = []
    for pg in doc["pages"]:
        slug = pg.get("scheme") or scheme_for(doc, pg["page"])
        name = config.SCHEME_BY_SLUG[slug]["name"] if slug in config.SCHEME_BY_SLUG else "HDFC Mutual Fund"
        body = re.sub(r"\s+", " ", pg["text"]).strip()
        for piece in pack(body):
            if len(piece) < 60 or is_performance(piece):
                continue
            out.append({
                "id": f"{doc['id']}-p{pg['page']}-{len(out):03d}",
                "doc_id": doc["id"], "title": doc["title"], "doc_type": doc["doc_type"],
                "scheme": slug, "scheme_name": name,
                "url": pg.get("url") or doc["url"], "page": pg["page"], "as_of": doc["as_of"],
                "text": piece,
                "ctext": f"{name} | {doc['doc_type']}: {piece}",
            })
    return out


def chunk_all() -> list[dict]:
    chunks: list[dict] = []
    for path in sorted(config.RAW_DIR.glob("*.json")):
        chunks.extend(chunk_document(json.loads(path.read_text(encoding="utf-8"))))
    return chunks


def save_chunks(chunks: list[dict]) -> None:
    config.CHUNKS_DIR.mkdir(parents=True, exist_ok=True)
    with open(config.CHUNKS_FILE, "w", encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
