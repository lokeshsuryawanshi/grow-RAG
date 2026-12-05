"""Phase 3: Embedding. all-MiniLM-L6-v2 (ONNX) -> NumPy vector index in data/index/."""
from __future__ import annotations

import json
from functools import lru_cache

import config


HF_REPO = "Xenova/all-MiniLM-L6-v2"  # ONNX export of sentence-transformers/all-MiniLM-L6-v2


class OnnxEmbedder:
    """all-MiniLM-L6-v2 on ONNX Runtime (same weights as the sentence-transformers
    model, but no PyTorch: ~100 MB RAM instead of ~400 MB)."""

    def __init__(self):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        local = config.MODEL_LOCAL_DIR
        if (local / "model.onnx").exists() and (local / "tokenizer.json").exists():
            model_path, tok_path = str(local / "model.onnx"), str(local / "tokenizer.json")  # shipped with the repo
        else:  # fallback for a checkout without models/: download once from Hugging Face
            from huggingface_hub import hf_hub_download

            cache = str(config.MODEL_DIR)

            def fetch(name: str) -> str:
                try:  # cache first: no network round-trip
                    return hf_hub_download(HF_REPO, name, cache_dir=cache, local_files_only=True)
                except Exception:
                    return hf_hub_download(HF_REPO, name, cache_dir=cache)

            model_path, tok_path = fetch("onnx/model.onnx"), fetch("tokenizer.json")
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


def load_chunks() -> list[dict]:
    with open(config.CHUNKS_FILE, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def build_index(chunks: list[dict] | None = None, batch: int = 32) -> int:
    """Embed every chunk's `ctext` and save vectors next to the chunk file.
    Idempotent: overwrites data/index/."""
    import numpy as np

    chunks = chunks or load_chunks()
    vecs = []
    for i in range(0, len(chunks), batch):
        vecs.extend(embed_texts([c["ctext"] for c in chunks[i : i + batch]]))
    config.INDEX_DIR.mkdir(parents=True, exist_ok=True)
    np.save(config.INDEX_DIR / "vectors.npy", np.array(vecs, dtype="float16"))
    (config.INDEX_DIR / "chunks.jsonl").write_text(
        "\n".join(json.dumps(c, ensure_ascii=False) for c in chunks), encoding="utf-8"
    )
    return len(vecs)


def warm_up() -> None:
    """Load the model and run one query so the first request is fast."""
    embed_texts(["warm up"])
