"""Writes the human-readable deliverables for Milestone 5 into deliverables/milestone5/."""
from __future__ import annotations

import csv
import email
import email.policy
import hashlib
import json
import re

import config
from pulse import feesources, reviews as rv, sinks

OUT = config.ROOT / "deliverables" / "milestone5"


def markdown_pulse(r: dict) -> str:
    e, f, m = r["explainer"], r["fee_issue"], r["meta"]
    lines = ["# Weekly Product Pulse", "", "```text", r["pulse"]["text"], "```", "",
             f"*{r['pulse']['words']} words (limit 250). {m['counts']['issue_reviews']} low-rated English reviews analysed from "
             f"{m['counts']['loaded']} collected ({m['window']['start']} to {m['window']['end']}).*", "",
             "## Fee explainer (reusable support snippet)", "", f"**{e['title']}**", ""]
    lines += [f"- {b}" for b in e["bullets"]]
    lines += ["", "Official sources:"] + [f"- [{l['label']}]({l['url']})" for l in e["links"]] + ["", f"Last checked: {e['last_checked']}", "",
              "## Fee issue found in the reviews", "", f"**{f['name']}**: {f['summary']}", "",
              f"- Mentioned in {f['mentions']} of {m['counts']['fee_scan']} reviews scanned; {f['low_rated_mentions']} were rated 1 to 3 stars; "
              f"{f['confused_mentions']} of those describe hidden, unexpected or unclear deductions.", ""]
    lines += [f"> \"{q['text']}\" ({q['rating']} star, {q['date']})" for q in f["quotes"]]
    return "\n".join(lines) + "\n"


def write(r: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "weekly_pulse.md").write_text(markdown_pulse(r), encoding="utf-8")
    (OUT / "insights.json").write_text(json.dumps({k: r[k] for k in ("meta", "themes", "top_themes", "quotes", "fee_issue")}, ensure_ascii=False, indent=2), encoding="utf-8")
    src = feesources.sources()
    with open(OUT / "sources.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["publisher", "title", "url", "checked"])
        for s in src.values():
            w.writerow([s["publisher"], s["title"], s["url"], s["checked"]])
    (OUT / "sources.md").write_text("# Official sources for the fee explainer\n\n" + "\n".join(
        f"{i}. [{s['title']}]({s['url']}) ({s['publisher']}, checked {s['checked']})" for i, s in enumerate(src.values(), 1)) + "\n", encoding="utf-8")


def reviews_sample(csv_path=None, n: int = 100, issue_share: float = 0.7) -> int:
    """A small, deterministic sample of the reviews CSV (about 70% low-rated English reviews, the rest mixed) for the submission."""
    rows = rv.load(csv_path) if csv_path else rv.load()
    pool = rv.english_only(rv.usable(rows))
    key = lambda r: hashlib.sha1(("sample" + r.id).encode()).hexdigest()
    low_all = sorted((r for r in pool if r.rating <= rv.ISSUE_MAX_RATING), key=key)
    rest_all = sorted((r for r in pool if r.rating > rv.ISSUE_MAX_RATING), key=key)
    rest = rest_all[: n - min(len(low_all), int(n * issue_share))]
    low = low_all[: n - len(rest)]                       # if there are too few of one kind, the other fills the sample
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "reviews_sample.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["review_id", "date", "rating", "text", "helpful_votes", "app_version"])
        for r in sorted(low + rest, key=lambda r: (r.date, r.id)):
            w.writerow([r.id, r.date, r.rating, r.text, r.helpful, r.version])
    return len(low) + len(rest)


def export_approved() -> list[str]:
    """After an approval run: copy the appended notes entry and the email draft (as readable text) into the deliverables folder."""
    made = []
    log = sinks.output_dir() / "weekly_pulse_log.md"
    if log.exists():
        entries = re.split(r"(?m)^(?=## Weekly Product Pulse and fee clarification)", log.read_text(encoding="utf-8"))
        entry = next((e for e in reversed(entries) if e.startswith("## Weekly Product Pulse")), None)
        if entry:
            (OUT / "notes_entry.md").write_text("# Notes/Doc: the entry appended after approval\n\n" + entry.strip() + "\n", encoding="utf-8")
            made.append("notes_entry.md")
    drafts = sorted((sinks.output_dir() / "drafts").glob("*.eml"), key=lambda p: p.stat().st_mtime)
    if drafts:
        msg = email.message_from_bytes(drafts[-1].read_bytes(), policy=email.policy.default)
        head = "\n".join(f"{k}: {msg[k]}" for k in ("Subject", "To", "X-Unsent") if msg[k] is not None)
        (OUT / "email_draft.txt").write_text(head + "\n\n" + msg.get_content(), encoding="utf-8")
        (OUT / "email_draft.eml").write_bytes(drafts[-1].read_bytes())
        made.append("email_draft.txt")
    return made
