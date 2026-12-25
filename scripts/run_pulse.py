"""Milestone 5: run the review-intelligence workflow and write data/pulse/latest.json plus the deliverable files.

    .venv/bin/python scripts/run_pulse.py              # uses the Groq key in .env
    .venv/bin/python scripts/run_pulse.py --no-llm     # templates only, no model calls
"""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pulse import deliverables, pipeline  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-llm", action="store_true")
    ap.add_argument("--export-approved", action="store_true",
                    help="only copy the approved notes entry and email draft from outputs/ into deliverables/milestone5/")
    args = ap.parse_args()
    if args.export_approved:
        print("exported:", deliverables.export_approved() or "nothing (approve the actions on /pulse.html first)")
        return
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    r = pipeline.run(use_llm=not args.no_llm)
    deliverables.write(r)
    print(f"reviews_sample.csv: {deliverables.reviews_sample()} rows")
    m = r["meta"]
    print(f"\n{m['counts']['loaded']} reviews ({m['window']['start']} to {m['window']['end']}), {m['counts']['issue_reviews']} low-rated analysed")
    print("themes:", [(t["label"], t["share_pct"]) for t in r["themes"]])
    print("fee issue:", r["fee_issue"]["name"], "|", r["fee_issue"]["summary"])
    print(f"pulse: {r['pulse']['words']} words | explainer: {len(r['explainer']['bullets'])} bullets | templates used for: {m['used_templates_for'] or 'nothing'}")
    print("\n" + r["pulse"]["text"] + "\n")
    print(r["explainer"]["title"])
    for b in r["explainer"]["bullets"]:
        print(" -", b)
    for l in r["explainer"]["links"]:
        print("  >", l["url"])
    print("Last checked:", r["explainer"]["last_checked"])


if __name__ == "__main__":
    main()
