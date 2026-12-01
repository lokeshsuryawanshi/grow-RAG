"""Download the 13 official HDFC PDFs listed in sources/manifest.csv (ingest=yes, files.hdfcfund.com).

    python scripts/fetch_sources.py

The saved web pages (sources/hdfc/*.pdf) must be saved by hand: hdfcfund.com blocks scripts.
"""
import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from rag import loading

for row in loading.read_manifest():
    if not row["url"].startswith("https://files.hdfcfund.com/"):
        continue
    dest = config.SOURCES_DIR / row["file"]
    if dest.exists():
        print("have", row["file"])
        continue
    dest.parent.mkdir(parents=True, exist_ok=True)
    r = requests.get(row["url"], headers={"User-Agent": config.USER_AGENT}, timeout=120)
    r.raise_for_status()
    dest.write_bytes(r.content)
    print("got ", row["file"], len(r.content))
