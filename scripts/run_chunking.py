"""Phase 2 runner: python scripts/run_chunking.py"""
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from rag import chunking


def main() -> int:
    chunks = chunking.chunk_all()
    chunking.save_chunks(chunks)
    print(f"{len(chunks)} chunks -> {config.CHUNKS_FILE}")
    print("by scheme  :", dict(Counter(c["scheme"] for c in chunks)))
    print("by doc type:", dict(Counter(c["doc_type"] for c in chunks)))
    print("max chars  :", max(len(c["text"]) for c in chunks))
    return 0


if __name__ == "__main__":
    sys.exit(main())
