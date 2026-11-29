import json

import config
from rag import chunking


def _chunks():
    return chunking.chunk_all()


def test_chunk_size_and_metadata():
    cs = _chunks()
    assert cs
    for c in cs:
        assert len(c["text"]) <= config.CHUNK_MAX_CHARS + len(c["scheme"]) + 5
        assert c["url"] in config.ALLOWED_URLS
        assert c["text"].startswith(c["scheme"])


def test_key_facts_present_per_scheme():
    cs = _chunks()
    for src in config.SOURCES[1:]:
        text = " ".join(c["text"] for c in cs if c["scheme"] == src["scheme"])
        for fact in ["Expense ratio", "Exit load", "Minimum SIP", "Lock-in", "Riskometer", "Benchmark"]:
            assert fact in text, (src["slug"], fact)


def test_no_performance_blocks():
    assert not any("Fund returns" in c["text"] or "Historic returns" in c["text"] for c in _chunks())


def test_only_allowlisted_sources_loaded():
    from rag import loading
    import pytest
    with pytest.raises(loading.DisallowedURLError):
        loading.fetch_html("https://groww.in/mutual-funds/some-other-fund")
