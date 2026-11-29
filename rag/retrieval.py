"""Phase 4a: Retrieval. Query embedding -> Chroma top-k, with scheme filter and score threshold."""
from __future__ import annotations

import re

import config
from rag import embedding

SCHEMES = [s for s in config.SOURCES if s["category"] != "AMC"]


def detect_schemes(question: str) -> list[str]:
    q = question.lower()
    return [s["scheme"] for s in SCHEMES if any(re.search(rf"\b{re.escape(a)}\b", q) for a in s["aliases"])]


def retrieve(question: str, k: int = config.TOP_K) -> list[dict]:
    """Return chunks [{text, url, scheme, section, fetched_at, score}] best-first.
    Empty list if nothing clears MIN_SIMILARITY."""
    col = embedding.get_collection()
    schemes = detect_schemes(question)
    where = None
    if len(schemes) == 1:
        where = {"scheme": schemes[0]}
    elif len(schemes) > 1:
        where = {"scheme": {"$in": schemes}}
    res = col.query(query_embeddings=embedding.embed_texts([question]), n_results=k, where=where)
    out = []
    for doc, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0]):
        score = 1 - dist
        if score >= config.MIN_SIMILARITY:
            out.append({"text": doc, "score": score, **meta})
    return out
