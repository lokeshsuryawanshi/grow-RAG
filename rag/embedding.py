"""Phase 3: Embedding. all-MiniLM-L6-v2 -> ChromaDB (persistent, cosine)."""
from __future__ import annotations

import json
from functools import lru_cache

import chromadb

import config


HF_REPO = "Xenova/all-MiniLM-L6-v2"  # ONNX export of sentence-transformers/all-MiniLM-L6-v2


class OnnxEmbedder:
    """all-MiniLM-L6-v2 on ONNX Runtime (same weights as the sentence-transformers
    model, but no PyTorch: ~100 MB RAM instead of ~400 MB)."""

    def __init__(self):
        import onnxruntime as ort
        from huggingface_hub import hf_hub_download
        from tokenizers import Tokenizer

        cache = str(config.MODEL_DIR)
        def fetch(name: str) -> str:
            try:  # cache first: no network round-trip at runtime
                return hf_hub_download(HF_REPO, name, cache_dir=cache, local_files_only=True)
            except Exception:
                return hf_hub_download(HF_REPO, name, cache_dir=cache)

        model_path = fetch("onnx/model.onnx")
        tok_path = fetch("tokenizer.json")
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 1
        self.session = ort.InferenceSession(model_path, opts, providers=["CPUExecutionProvider"])
        self.inputs = {i.name for i in self.session.get_inputs()}
        self.tok = Tokenizer.from_file(tok_path)
        self.tok.enable_truncation(max_length=256)
        self.tok.enable_padding()

    def __call__(self, texts: list[str]):
        import numpy as np

        enc = self.tok.encode_batch(texts)
        ids = np.array([e.ids for e in enc], dtype="int64")
        mask = np.array([e.attention_mask for e in enc], dtype="int64")
        feed = {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)}
        out = self.session.run(None, {k: v for k, v in feed.items() if k in self.inputs})[0]
        m = mask[..., None].astype("float32")
        pooled = (out * m).sum(1) / np.clip(m.sum(1), 1e-9, None)  # mean pooling
        return pooled / np.linalg.norm(pooled, axis=1, keepdims=True)


@lru_cache(maxsize=1)
def get_model() -> OnnxEmbedder:
    return OnnxEmbedder()


def embed_texts(texts: list[str]) -> list[list[float]]:
    return get_model()(texts).astype("float32").tolist()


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
