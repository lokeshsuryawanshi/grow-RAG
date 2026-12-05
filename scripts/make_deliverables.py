"""Generate deliverables/: source list, sample Q&A (run live through the assistant) and disclaimer."""
import csv
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from rag import pipeline

OUT = config.ROOT / "deliverables"
OUT.mkdir(exist_ok=True)

DISCLAIMER = "Facts-only. No investment advice."
FULL_DISCLAIMER = (
    "Facts-only. No investment advice. Please don't share personal details "
    "(PAN, Aadhaar, account numbers, OTPs, emails or phone numbers)."
)

QUESTIONS = [
    "What is the exit load of HDFC Mid Cap Fund?",
    "What is the lock-in period of HDFC ELSS Tax Saver Fund?",
    "What is the expense ratio of HDFC Large Cap Fund?",
    "Who is the benchmark index for HDFC Flexi Cap Fund?",
    "What is the riskometer level of HDFC Mid Cap Fund?",
    "What is the minimum application amount for HDFC ELSS Tax Saver Fund?",
    "Compare the expense ratio of Large Cap and Mid Cap",
    "How will I get my account statement after investing?",
    "Should I buy HDFC Large Cap Fund?",
    "What returns did HDFC Mid Cap give in the last 3 years?",
    "How to download capital-gains statement?",
    "How many risk levels does the SEBI riskometer have?",
    "What is a Direct Plan?",
]


def write_public_sources(rows: list[dict]) -> None:
    """public/sources.json feeds the "Sources" sheet in the web UI."""
    import json

    items = [{"title": r["title"], "type": r["doc_type"], "as_of": r["as_of"], "url": r["url"]} for r in rows if r["ingest"] == "yes"]
    (config.ROOT / "public" / "sources.json").write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")


def main():
    rows = list(csv.DictReader(open(config.MANIFEST, encoding="utf-8")))
    write_public_sources(rows)
    shutil.copy(config.MANIFEST, OUT / "sources.csv")
    lines = ["# Source list", "", "Official public documents used by the assistant (HDFC Mutual Fund).", "",
             "| # | Document | Type | As of | Used | URL | Notes |", "|---|---|---|---|---|---|---|"]
    for i, r in enumerate(rows, 1):
        used = "yes" if r["ingest"] == "yes" else "no (" + r["note"] + ")"
        note = r["note"] if r["ingest"] == "yes" and len(r["note"]) > 3 else ""
        lines.append(f"| {i} | {r['title']} | {r['doc_type']} | {r['as_of']} | {used} | {r['url']} | {note} |")
    (OUT / "sources.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    qa = ["# Sample Q&A", "", f"Answers produced by the live assistant. Disclaimer shown in the UI: *{DISCLAIMER}*", ""]
    for q in QUESTIONS:
        r = pipeline.answer(q)
        qa.append(f"**Q: {q}**  ")
        qa.append(f"A: {r['answer']}  ")
        if r.get("rows"):
            for row in r["rows"]:
                qa.append(f"- {row['scheme']}: {row['short']} ([source]({row['url']}))  ")
        if r.get("citation") and not r.get("rows"):
            qa.append(f"Source: [{r['citation']['label']}]({r['citation']['url']})  ")
        if r.get("last_updated"):
            qa.append(f"Last updated from sources: {r['last_updated']}  ")
        qa.append(f"_type: {r['type']}_")
        qa.append("")
    (OUT / "sample_qa.md").write_text("\n".join(qa), encoding="utf-8")
    (OUT / "disclaimer.md").write_text(f"# Disclaimer snippet used in the UI\n\n> {DISCLAIMER}\n\nFooter (under the input box):\n\n> {FULL_DISCLAIMER}\n", encoding="utf-8")
    print("wrote", [p.name for p in OUT.iterdir()])


if __name__ == "__main__":
    main()
