"""Milestone 5: download recent public Google Play reviews for the Groww app into one CSV.

    .venv/bin/python scripts/fetch_reviews.py                 # last 10 weeks, newest first
    .venv/bin/python scripts/fetch_reviews.py --weeks 12 --max 4000

Only public review text, star rating, date, app version and "helpful" votes are kept. Reviewer names, avatars and
the Play review id are NOT saved (the id is replaced by a short hash), and obvious personal data in the text
(phone, email, PAN, Aadhaar, account numbers, OTPs) is masked before the file is written.
Needs: pip install google-play-scraper   (listed in requirements-build.txt)
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pulse import reviews as rv  # noqa: E402

APP_ID = "com.nextbillion.groww"
OUT = Path(__file__).resolve().parent.parent / "data" / "reviews" / "groww_reviews.csv"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--weeks", type=int, default=10, help="how far back to go (8 to 12 weeks for the assignment)")
    ap.add_argument("--max", type=int, default=3000, help="stop after this many reviews")
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args()

    from google_play_scraper import Sort, reviews

    cutoff = datetime.now() - timedelta(weeks=args.weeks)
    rows, token, seen = [], None, set()
    while len(rows) < args.max:
        batch, token = reviews(APP_ID, lang="en", country="in", sort=Sort.NEWEST, count=200, continuation_token=token)
        if not batch:
            break
        stop = False
        for r in batch:
            if r["at"] < cutoff:
                stop = True
                continue
            rid = hashlib.sha1(r["reviewId"].encode()).hexdigest()[:10]
            if rid in seen:
                continue
            seen.add(rid)
            text = rv.clean_text(r["content"] or "")
            if text:
                rows.append({"review_id": rid, "date": r["at"].strftime("%Y-%m-%d"), "rating": r["score"], "text": text,
                             "helpful_votes": r["thumbsUpCount"], "app_version": r["reviewCreatedVersion"] or ""})
        print(f"  fetched {len(rows)} reviews so far (oldest in batch: {batch[-1]['at']:%Y-%m-%d})", flush=True)
        if stop or token is None:
            break
        time.sleep(0.5)
    rows.sort(key=lambda x: x["date"], reverse=True)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["review_id", "date", "rating", "text", "helpful_votes", "app_version"])
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {len(rows)} reviews to {args.out} ({rows[-1]['date']} to {rows[0]['date']})" if rows else "no reviews found")


if __name__ == "__main__":
    main()
