"""Evaluate the assistant on tests/eval_set.json.

    python scripts/eval.py                      # uses GROQ_MODEL from .env
    python scripts/eval.py --model openai/gpt-oss-20b
"""
import argparse
import json
import os
import re
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rag import pipeline  # noqa: E402


def run(q):
    t0, first, text, meta = time.time(), None, "", {}
    for ev in pipeline.stream(q):
        if ev["event"] == "meta":
            meta = ev
        elif ev["event"] == "delta":
            first = first if first is not None else time.time() - t0
            text += ev["text"]
    return meta, pipeline.generation.clean_output(text), (first if first is not None else time.time() - t0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model")
    ap.add_argument("--verbose", action="store_true")
    a = ap.parse_args()
    if a.model:
        os.environ["LLM_MODEL"] = a.model
    items = json.loads((Path(__file__).resolve().parent.parent / "tests" / "eval_set.json").read_text())
    ok, rag_ok, rag_n, lat_rag, lat_all = 0, 0, 0, [], []
    for it in items:
        meta, text, lat = run(it["q"])
        passed = meta.get("type") == it["type"] and all(re.search(p, text, re.I) for p in it["must"])
        if passed and it.get("cite"):
            passed = it["cite"] in (meta.get("citation") or {}).get("url", "")
        if passed and it["type"] in ("answer", "comparison"):  # every factual answer: one link + date
            passed = bool((meta.get("citation") or {}).get("url")) and bool(meta.get("last_updated"))
        ok += passed
        lat_all.append(lat)
        if meta.get("source") == "rag" or (it["type"] == "answer" and meta.get("source") != "facts"):
            rag_n += 1
            rag_ok += passed
            lat_rag.append(lat)
        if a.verbose or not passed:
            print(("PASS " if passed else "FAIL ") + f"[{meta.get('type')}/{meta.get('source','-')}] {it['q']}\n      -> {text[:160]}")
    print(f"\nmodel={os.getenv('LLM_MODEL', 'default')}")
    print(f"overall   {ok}/{len(items)}")
    print(f"LLM path  {rag_ok}/{rag_n}   median first-token {statistics.median(lat_rag)*1000:.0f} ms" if lat_rag else "LLM path  n/a")
    print(f"all       median first-token {statistics.median(lat_all)*1000:.0f} ms, max {max(lat_all)*1000:.0f} ms")


if __name__ == "__main__":
    main()
