import csv
import json

import config
from rag import chunking, facts


def test_manifest_lists_only_official_sources():
    rows = list(csv.DictReader(open(config.MANIFEST, encoding="utf-8")))
    assert 15 <= len(rows) <= 25
    for r in rows:
        assert r["url"].startswith(("https://files.hdfcfund.com/", "https://www.hdfcfund.com/")), r["url"]
        assert r["as_of"]


def test_chunks_have_metadata_and_no_performance_tables():
    cs = [json.loads(l) for l in open(config.CHUNKS_FILE, encoding="utf-8")]
    assert len(cs) > 500
    for c in cs:
        for k in ("url", "page", "as_of", "scheme_name", "doc_type", "ctext"):
            assert c[k] not in (None, "")
        assert len(c["text"]) <= config.CHUNK_MAX_CHARS + 60
        assert not chunking.is_performance(c["text"])


def test_every_scheme_has_all_key_facts_with_source_and_date():
    store = facts.load()
    for s in config.SCHEMES:
        for k in ("expense_ratio", "exit_load", "min_sip", "lock_in", "riskometer", "benchmark", "fund_manager", "entry_load"):
            f = store[s["slug"]][k]
            assert f["value"] and f["url"].startswith("https://") and f["as_of"]
        assert "nav" not in store[s["slug"]] and "aum" not in store[s["slug"]]  # volatile: not stored


def test_known_values_match_official_pages():
    store = facts.load()
    assert store["elss"]["lock_in"]["value"] == "3 years"
    assert store["large-cap"]["expense_ratio"]["value"] == "0.99"
    assert store["mid-cap"]["min_sip"]["value"] == "100"
