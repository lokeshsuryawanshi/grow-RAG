"""Phase 1 runner: python scripts/run_loading.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from rag import loading


def main() -> int:
    failures = 0
    for src in config.SOURCES:
        try:
            doc = loading.load_source(src)
            path = loading.save_document(src, doc)
            print(f"OK   {src['slug']:<22} {len(doc['text']):>6} chars  -> {path}")
        except Exception as e:  # keep going so one bad page doesn't hide the rest
            failures += 1
            print(f"FAIL {src['slug']:<22} {type(e).__name__}: {e}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
