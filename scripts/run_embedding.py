"""Phase 3 runner: python scripts/run_embedding.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rag import embedding


def main() -> int:
    chunks = embedding.load_chunks()
    n = embedding.build_index(chunks)
    print(f"embedded {n} / {len(chunks)} chunks -> data/index/")
    return 0 if n == len(chunks) else 1


if __name__ == "__main__":
    sys.exit(main())
