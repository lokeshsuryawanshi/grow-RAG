"""The official fee sources (sources/fees/): passages and a tiny retriever over them.

Same idea as the FAQ assistant's retrieval, at a smaller scale: the explainer may only use these passages.
"""
from __future__ import annotations

import csv
import re

import numpy as np

import config

FEES_DIR = config.SOURCES_DIR / "fees"
MAX_CHARS = 1800   # short help articles stay in one passage, so headings like "Intraday Charges" stay attached to their rates


def sources() -> dict[str, dict]:
    with open(FEES_DIR / "manifest.csv", newline="", encoding="utf-8") as f:
        return {r["id"]: r for r in csv.DictReader(f)}


def passages() -> list[dict]:
    out = []
    for sid, meta in sources().items():
        text = (FEES_DIR / meta["file"]).read_text(encoding="utf-8")
        buf = ""
        for line in text.split("\n"):
            line = line.strip()
            if not line:
                continue
            if buf and len(buf) + len(line) > MAX_CHARS:
                out.append({"source_id": sid, "text": buf.strip()})
                buf = ""
            buf += line + "\n"
        if buf.strip():
            out.append({"source_id": sid, "text": buf.strip()})
    for i, p in enumerate(out):
        p["id"] = i
    return out


def _words(t: str) -> set[str]:
    return set(re.findall(r"[a-z0-9₹%.]{3,}", t.lower()))


def retrieve(query: str, k: int = 6) -> list[dict]:
    """Best passages first: cosine similarity (MiniLM) plus a small keyword-overlap bonus."""
    from rag import embedding

    ps = passages()
    vecs = np.array(embedding.embed_texts([p["text"] for p in ps]), dtype="float32")
    q = np.array(embedding.embed_texts([query])[0], dtype="float32")
    qw = _words(query)
    scored = []
    for p, s in zip(ps, vecs @ q):
        kw = len(qw & _words(p["text"])) / max(len(qw), 1)
        scored.append((float(s) + 0.3 * kw, p))
    scored.sort(key=lambda x: -x[0])
    # the best passage of every source first, so a regulator or depository document is never crowded out by the
    # platform's own pages; then the rest by score
    first, seen = [], set()
    for sc, p in scored:
        if p["source_id"] not in seen:
            seen.add(p["source_id"])
            first.append((sc, p))
    rest = [x for x in scored if x not in first]
    meta = sources()
    return [{**p, "score": round(sc, 3), "title": meta[p["source_id"]]["title"], "url": meta[p["source_id"]]["url"],
             "publisher": meta[p["source_id"]]["publisher"], "checked": meta[p["source_id"]]["checked"]}
            for sc, p in (first + rest)[:k]]
