"""Phase 3: Embedding. all-MiniLM-L6-v2 -> ChromaDB (persistent, cosine)."""
from __future__ import annotations

import json
from functools import lru_cache

import chromadb

import config


@lru_cache(maxsize=1)
def get_model():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(config.EMBED_MODEL)


def embed_texts(texts: list[str]) -> list[list[float]]:
    return get_model().encode(texts, normalize_embeddings=True, show_progress_bar=False).tolist()


@lru_cache(maxsize=1)
def get_client():
    config.CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(config.CHROMA_DIR))


@lru_cache(maxsize=1)
def get_collection():
    return get_client().get_collection(config.COLLECTION)


def warm_up() -> None:
    """Load model + collection and run one query so the first request is fast."""
    get_collection()
    embed_texts(["warm up"])


def load_chunks() -> list[dict]:
    with open(config.CHUNKS_FILE, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def build_index(chunks: list[dict] | None = None) -> int:
    """Idempotent: drops and rebuilds the collection."""
    chunks = chunks or load_chunks()
    get_collection.cache_clear()
    client = get_client()
    try:
        client.delete_collection(config.COLLECTION)
    except Exception:
        pass
    col = client.create_collection(config.COLLECTION, metadata={"hnsw:space": "cosine"})
    col.add(
        ids=[c["id"] for c in chunks],
        documents=[c["text"] for c in chunks],
        embeddings=embed_texts([c["text"] for c in chunks]),
        metadatas=[{k: c[k] for k in ("url", "scheme", "category", "section", "fetched_at")} for c in chunks],
    )
    return col.count()
