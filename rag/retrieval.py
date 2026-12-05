"""Phase 4a: Hybrid retrieval.

Dense (MiniLM cosine over a NumPy matrix) + BM25 keyword search, fused with
reciprocal-rank fusion. Scheme names in the question restrict the candidate set.
Small corpus (~1.5k chunks), so brute force is instant and needs no vector DB.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache

import numpy as np
from rank_bm25 import BM25Okapi

import config
from rag import embedding

STOP = set("the a an of is are what which for in on to and or me my tell about does do how can i it its this that with by be as at from".split())
DOC_WEIGHT = {"Scheme page": 1.15, "Fund Facts": 1.1, "KIM": 1.05, "Monthly factsheet": 1.0, "SID": 0.95,
              # short, self-contained FAQ answers beat long legal text for general questions
              "FAQ page": 1.1, "AMFI FAQ": 1.1, "Service page": 1.1, "Registrar page": 1.1, "TER report": 1.1}
RRF_K = 60
POOL = 40
MIN_DENSE = 0.30   # best cosine similarity needed, else "no result"


def tokenize(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9₹%.]+", text.lower()) if w not in STOP and len(w) > 1]


class Index:
    def __init__(self):
        self.chunks = [json.loads(l) for l in (config.INDEX_DIR / "chunks.jsonl").read_text(encoding="utf-8").splitlines() if l]
        self.vecs = np.load(config.INDEX_DIR / "vectors.npy").astype("float32")
        self.bm25 = BM25Okapi([tokenize(c["ctext"]) for c in self.chunks])
        self.slugs = np.array([c["scheme"] for c in self.chunks])


@lru_cache(maxsize=1)
def get_index() -> Index:
    return Index()


def detect_schemes(question: str) -> list[str]:
    """Scheme slugs named in the question."""
    q = question.lower()
    return [s["slug"] for s in config.SCHEMES if any(re.search(rf"(?<![a-z]){re.escape(a)}(?![a-z])", q) for a in s["aliases"])]


def retrieve(question: str, k: int = config.TOP_K, schemes: list[str] | None = None) -> list[dict]:
    """Best-first chunks [{...chunk fields, score (dense cosine), rrf}]. [] if nothing relevant."""
    ix = get_index()
    schemes = schemes if schemes is not None else detect_schemes(question)
    mask = np.ones(len(ix.chunks), dtype=bool)
    if schemes:
        mask = np.isin(ix.slugs, schemes + ["all"])

    q = np.array(embedding.embed_texts([question])[0], dtype="float32")
    dense = ix.vecs @ q
    dense_m = np.where(mask, dense, -1.0)
    bm = ix.bm25.get_scores(tokenize(question))
    bm_m = np.where(mask, bm, -1.0)

    fused: dict[int, float] = {}
    for scores in (dense_m, bm_m):
        for rank, i in enumerate(np.argsort(-scores)[:POOL]):
            if scores[i] <= 0 and scores is bm_m:
                continue
            fused[int(i)] = fused.get(int(i), 0.0) + 1.0 / (RRF_K + rank + 1)
    ranked = sorted(fused, key=lambda i: fused[i] * DOC_WEIGHT.get(ix.chunks[i]["doc_type"], 1.0), reverse=True)[:k]
    out = [{**ix.chunks[i], "score": float(dense[i]), "rrf": fused[i]} for i in ranked]
    if not out or max(c["score"] for c in out[:3]) < MIN_DENSE:
        return []
    # context expansion: add the chunk right after each of the top 2 (same doc and page), where
    # a list or table often continues
    seen = set(ranked)
    for i in ranked[:2]:
        j = i + 1
        if j < len(ix.chunks) and j not in seen and ix.chunks[j]["doc_id"] == ix.chunks[i]["doc_id"] and ix.chunks[j]["page"] == ix.chunks[i]["page"]:
            out.append({**ix.chunks[j], "score": float(dense[j]), "rrf": 0.0})
            seen.add(j)
    return out
