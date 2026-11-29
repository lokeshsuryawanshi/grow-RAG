"""Phase 2: Chunking.

Strategy: structure-aware.
  1. "Key facts": one small chunk per fact line (sharpest retrieval for lookups
     like "exit load" / "minimum SIP").
  2. Page content: split on known section headings (Holdings, Minimum investments,
     Exit load/stamp duty/tax, Fund management, About, ...), then sentence-split to
     CHUNK_MAX_CHARS with CHUNK_OVERLAP_CHARS overlap.
  3. Every chunk is prefixed with the scheme name so scheme-specific queries match.
Holdings are compacted into a "Top holdings" summary; manager "also manages" lists
are dropped as noise.
"""
from __future__ import annotations

import json
import re

import config

HEADINGS = {
    "Holdings (": "Holdings",
    "Minimum investments": "Minimum investments",
    "Understand terms": "Glossary",
    "Exit load, stamp duty and tax": "Exit load, stamp duty and tax",
    "Fund management": "Fund management",
    "About": "About the fund and fund house",
}


def split_sections(page_lines: list[str]) -> list[tuple[str, list[str]]]:
    sections: list[tuple[str, list[str]]] = []
    name, buf = "Overview", []
    for line in page_lines:
        hit = next((v for k, v in HEADINGS.items() if line == k or (k.endswith("(") and line.startswith(k))), None)
        if hit:
            if buf:
                sections.append((name, buf))
            name, buf = hit, [] if hit != "Holdings" else []
            if hit == "Holdings":
                continue
        buf.append(line)
    if buf:
        sections.append((name, buf))
    return sections


def compact_holdings(lines: list[str], top_n: int = 10) -> str:
    """Rows are [name, sector, instrument, pct] after a 4-line header."""
    try:
        start = lines.index("Assets") + 1
    except ValueError:
        return ""
    end = lines.index("See All") if "See All" in lines else len(lines)
    rows = lines[start:end]
    items = []
    for i in range(0, len(rows) - 3, 4):
        name, sector, _inst, pct = rows[i : i + 4]
        items.append(f"{name} ({sector}, {pct})")
    total = len(items)
    return f"Top {min(top_n, total)} holdings out of {total}: " + "; ".join(items[:top_n]) + "."


def clean_management(lines: list[str]) -> list[str]:
    out, skip = [], False
    for l in lines:
        if l == "Also manages these schemes":
            skip = True
            continue
        if skip and re.fullmatch(r"[A-Z]{2}", l):  # next manager's initials
            skip = False
        if not skip and l not in ("View details", "- Present"):
            out.append(l)
    return out


def sentence_split(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def pack(text: str) -> list[str]:
    """Pack sentences into <= CHUNK_MAX_CHARS pieces with tail overlap."""
    if len(text) <= config.CHUNK_MAX_CHARS:
        return [text]
    chunks, cur = [], ""
    for s in sentence_split(text):
        while len(s) > config.CHUNK_MAX_CHARS:  # pathological long sentence
            if cur:
                chunks.append(cur)
                cur = ""
            chunks.append(s[: config.CHUNK_MAX_CHARS])
            s = s[config.CHUNK_MAX_CHARS - config.CHUNK_OVERLAP_CHARS :]
        if cur and len(cur) + 1 + len(s) > config.CHUNK_MAX_CHARS:
            chunks.append(cur)
            cur = cur[-config.CHUNK_OVERLAP_CHARS :].split(" ", 1)[-1] + " " + s
        else:
            cur = f"{cur} {s}".strip()
    if cur:
        chunks.append(cur)
    return chunks


def chunk_document(doc: dict, slug: str) -> list[dict]:
    text = doc["text"]
    facts_part, _, page_part = text.partition("## Page content\n")
    facts = [l for l in facts_part.replace("## Key facts\n", "").split("\n") if l.strip()]
    base = {k: doc[k] for k in ("url", "scheme", "category", "fetched_at")}
    out: list[dict] = []

    def add(section: str, body: str):
        for j, piece in enumerate(pack(body)):
            out.append({**base, "id": f"{slug}-{len(out):03d}", "section": section,
                        "text": f"{doc['scheme']} - {piece}"})

    for f in facts:
        add("Key facts", f)

    if doc["category"] == "AMC":  # keep AMC summary lines together
        body = " ".join(l for l in page_part.split("\n") if l)
        add("AMC summary", body)
        return out

    for name, lines in split_sections([l for l in page_part.split("\n") if l]):
        if name == "Holdings":
            body = compact_holdings(lines)
        elif name == "Glossary":
            body = " ".join(lines[1:])  # skip the heading line
        elif name == "Fund management":
            body = " ".join(clean_management(lines[1:]))
        else:
            body = " ".join(lines[1:] if name != "Overview" else lines)
        if name == "Minimum investments":
            body = "Minimum investments: " + " ".join(lines[1:]).replace("Min. for", "| Min. for").lstrip("| ")
        if body.strip():
            add(name, body)
    return out


def chunk_all() -> list[dict]:
    chunks: list[dict] = []
    for src in config.SOURCES:
        doc = json.loads((config.RAW_DIR / f"{src['slug']}.json").read_text(encoding="utf-8"))
        chunks.extend(chunk_document(doc, src["slug"]))
    return chunks


def save_chunks(chunks: list[dict]) -> None:
    config.CHUNKS_DIR.mkdir(parents=True, exist_ok=True)
    with open(config.CHUNKS_FILE, "w", encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
