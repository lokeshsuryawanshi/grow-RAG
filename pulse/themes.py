"""Step 1b: group reviews into at most 5 themes (embeddings + k-means), then describe each theme.

Everything here is deterministic (fixed seed) and runs on NumPy; the only model is the MiniLM embedder the
FAQ assistant already ships. An LLM is used afterwards only to *name* the clusters, never to assign reviews.
"""
from __future__ import annotations

import hashlib
import math
import re
from collections import Counter
from dataclasses import dataclass, field

import numpy as np

import config
from pulse.reviews import Review

MAX_THEMES = 5
SEED = 7
CACHE = config.DATA_DIR / "pulse" / "review_vectors.npz"

STOP = set("""the a an and or but if so to of in on at for with from by as is are was were be been being it its this that these those
i me my we our you your they their he she him her not no do does did done have has had having will would can could should just very
too more most also than then there here when what which who how why all any some one two get got use used using app apps groww
please pls really like good bad""".split())


def _tokens(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z][a-z']+", text.lower()) if w not in STOP and len(w) > 2]


def _h(text: str) -> str:
    return hashlib.sha1(text.encode()).hexdigest()[:16]


def embed_reviews(reviews: list[Review], use_cache: bool = True) -> np.ndarray:
    """(n, 384) unit vectors. Vectors are cached on disk per review text, so reruns and subsets are instant."""
    from rag import embedding

    cache: dict[str, np.ndarray] = {}
    if use_cache and CACHE.exists():
        z = np.load(CACHE, allow_pickle=False)
        if "keys" in z.files:   # an older cache layout is simply ignored and rebuilt
            cache = dict(zip(z["keys"].tolist(), z["vecs"]))
    missing = [r.text for r in reviews if _h(r.text) not in cache]
    for i in range(0, len(missing), 64):
        for t, v in zip(missing[i:i + 64], embedding.embed_texts(missing[i:i + 64])):
            cache[_h(t)] = np.array(v, dtype="float32")
    if missing and use_cache:
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(CACHE, keys=np.array(list(cache)), vecs=np.array(list(cache.values()), dtype="float32"))
    return np.array([cache[_h(r.text)] for r in reviews], dtype="float32")


def kmeans(X: np.ndarray, k: int, seed: int = SEED, iters: int = 60) -> tuple[np.ndarray, np.ndarray]:
    """Spherical k-means (cosine) with k-means++ seeding. Returns (labels, unit centroids)."""
    rng = np.random.default_rng(seed)
    n = len(X)
    centers = [X[rng.integers(n)]]
    for _ in range(1, k):
        d = 1 - np.max(X @ np.array(centers).T, axis=1)          # cosine distance to the nearest chosen centre
        p = np.clip(d, 0, None) ** 2
        centers.append(X[rng.choice(n, p=p / p.sum())])
    C = np.array(centers)
    labels = np.zeros(n, dtype=int)
    for _ in range(iters):
        new = np.argmax(X @ C.T, axis=1)
        if _ and np.array_equal(new, labels):
            break
        labels = new
        for j in range(k):
            m = X[labels == j]
            if len(m):
                v = m.mean(0)
                C[j] = v / (np.linalg.norm(v) + 1e-9)
    return labels, C


def silhouette(X: np.ndarray, labels: np.ndarray) -> float:
    """Mean silhouette with cosine distance (n is a few thousand, so the full matrix is fine)."""
    D = 1 - X @ X.T
    s = []
    ks = np.unique(labels)
    for i in range(len(X)):
        same = labels == labels[i]
        same[i] = False
        if not same.any():
            continue
        a = D[i, same].mean()
        b = min(D[i, labels == j].mean() for j in ks if j != labels[i])
        s.append((b - a) / max(a, b, 1e-9))
    return float(np.mean(s))


def fit(X: np.ndarray, k_range=(4, 5), restarts: int = 4) -> tuple[np.ndarray, np.ndarray, dict]:
    """Best of a few seeds for each k in k_range (never more than MAX_THEMES), judged by silhouette."""
    best = None
    scores = {}
    for k in k_range:
        if k > MAX_THEMES:
            continue
        for s in range(restarts):
            labels, C = kmeans(X, k, seed=SEED + s)
            if len(np.unique(labels)) < k:
                continue
            sc = silhouette(X, labels)
            scores[f"k={k},seed={SEED + s}"] = round(sc, 4)
            if best is None or sc > best[0]:
                best = (sc, labels, C, k)
    sc, labels, C, k = best
    return labels, C, {"k": k, "silhouette": round(sc, 4)}


@dataclass
class Theme:
    id: int
    size: int
    share: float                 # share of analysed reviews
    avg_rating: float
    low_share: float             # share of the theme rated 1 to 3 stars
    terms: list[str]
    review_idx: list[int] = field(repr=False)
    nearest: list[int] = field(repr=False)     # review indices closest to the centroid, best first
    label: str = ""
    description: str = ""


def distinctive_terms(texts: list[str], labels: np.ndarray, j: int, top: int = 8) -> list[str]:
    """Words that are much more common inside theme j than outside it (smoothed log-odds)."""
    docs = [set(_tokens(t)) for t in texts]
    inside = Counter(w for d, l in zip(docs, labels) if l == j for w in d)
    outside = Counter(w for d, l in zip(docs, labels) if l != j for w in d)
    n_in, n_out = int((labels == j).sum()), int((labels != j).sum())
    scored = []
    for w, c in inside.items():
        if c < 5:
            continue
        scored.append((math.log((c + 1) / (n_in + 2)) - math.log((outside.get(w, 0) + 1) / (n_out + 2)), w))
    return [w for _, w in sorted(scored, reverse=True)[:top]]


def describe(reviews: list[Review], X: np.ndarray, labels: np.ndarray, C: np.ndarray) -> list[Theme]:
    texts = [r.text for r in reviews]
    themes = []
    for j in range(C.shape[0]):
        idx = np.where(labels == j)[0]
        sims = X[idx] @ C[j]
        order = idx[np.argsort(-sims)]
        ratings = np.array([reviews[i].rating for i in idx])
        themes.append(Theme(id=j, size=len(idx), share=len(idx) / len(reviews), avg_rating=float(ratings.mean()),
                            low_share=float((ratings <= 3).mean()), terms=distinctive_terms(texts, labels, j),
                            review_idx=idx.tolist(), nearest=order.tolist()))
    return sorted(themes, key=lambda t: -t.size)
