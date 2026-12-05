import csv
import json

import config
from rag import chunking, facts


OFFICIAL_HOSTS = (
    "https://files.hdfcfund.com/", "https://www.hdfcfund.com/",          # the AMC
    "https://www.sebi.gov.in/",                                         # regulator
    "https://www.amfiindia.com/",                                       # industry body
    "https://www.camsonline.com/",                                      # HDFC MF's registrar
)


def test_manifest_lists_only_official_sources():
    rows = [r for r in csv.DictReader(open(config.MANIFEST, encoding="utf-8")) if r["ingest"] == "yes"]
    assert 15 <= len(rows) <= 25
    for r in rows:
        assert r["url"].startswith(OFFICIAL_HOSTS), r["url"]
        assert r["as_of"]


def test_new_sources_are_indexed_with_the_right_scheme():
    cs = [json.loads(l) for l in open(config.CHUNKS_FILE, encoding="utf-8")]
    by_type = {}
    for c in cs:
        by_type.setdefault(c["doc_type"], []).append(c)
    for t in ("SEBI circular", "AMFI FAQ", "Registrar page", "FAQ page", "Service page", "TER report"):
        assert by_type.get(t), t
    # general documents are not tied to one scheme (guards against page-number collisions with the factsheet)
    for t in ("SEBI circular", "AMFI FAQ", "Registrar page", "FAQ page", "Service page"):
        assert {c["scheme"] for c in by_type[t]} == {"all"}, t
    # the TER report has one block per scheme
    assert {c["scheme"] for c in by_type["TER report"]} == {s["slug"] for s in config.SCHEMES}
    # FAQ answers cite the sub-page they came from
    assert any(c["url"].endswith("/redemption-related-faqs") for c in by_type["FAQ page"])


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
