"""CLI: python scripts/ask.py "What is the exit load of HDFC Mid Cap Fund?" """
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rag import pipeline

if __name__ == "__main__":
    q = " ".join(sys.argv[1:]) or input("Question: ")
    print(json.dumps(pipeline.answer(q), indent=2, ensure_ascii=False))
