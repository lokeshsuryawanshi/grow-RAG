"""Phase 1 runner: python scripts/run_loading.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rag import loading


def main() -> int:
    rows = loading.read_manifest()
    bad = 0
    for row in rows:
        if row["ingest"].strip().lower() != "yes":
            print(f"SKIP {row['id']:<22} ({row['note']})")
            continue
        try:
            doc = loading.load_document(row)
            loading.save_document(doc)
            chars = sum(len(p["text"]) for p in doc["pages"])
            print(f"OK   {row['id']:<22} {len(doc['pages']):>3} pages {chars:>7} chars")
        except Exception as e:
            bad += 1
            print(f"FAIL {row['id']:<22} {type(e).__name__}: {e}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
