"""Phase 3 runner: python scripts/run_embedding.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rag import embedding


def main() -> int:
    chunks = embedding.load_chunks()
    n = embedding.build_index(chunks)
    print(f"indexed {n} / {len(chunks)} chunks")
    col = embedding.get_collection()
    for q in ["exit load of mid cap fund", "ELSS lock-in period", "minimum SIP", "benchmark of flexi cap"]:
        r = col.query(query_embeddings=embedding.embed_texts([q]), n_results=2)
        print(f"\nQ: {q}")
        for d, dist in zip(r["documents"][0], r["distances"][0]):
            print(f"  {1 - dist:.2f}  {d[:110]}")
    return 0 if n == len(chunks) else 1


if __name__ == "__main__":
    sys.exit(main())
