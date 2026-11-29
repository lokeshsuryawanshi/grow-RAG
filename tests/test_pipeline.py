import re

import pytest

from rag import generation, pipeline


@pytest.fixture(autouse=True)
def no_llm(monkeypatch):
    """Force the extractive fallback so tests don't need a Groq key or network."""
    monkeypatch.setattr(generation, "generate", lambda q, c: (_ for _ in ()).throw(generation.MissingKeyError()))


def test_factual_answer_format():
    r = pipeline.answer("What is the lock-in period of HDFC ELSS Tax Saver Fund?")
    assert r["type"] == "answer"
    assert "3 years" in r["answer"]
    assert r["citation"]["url"].endswith("hdfc-elss-tax-saver-fund-direct-plan-growth")
    assert r["last_updated"]
    assert len(re.split(r"(?<=[.!?])\s+", r["answer"])) <= 3
    assert "http" not in r["answer"]


def test_scheme_filter_gives_right_scheme():
    r = pipeline.answer("benchmark of flexi cap")
    assert "NIFTY 500" in r["answer"] and "flexi" in r["citation"]["url"] or "equity-fund" in r["citation"]["url"]


def test_advice_refused_without_llm():
    assert pipeline.answer("Should I buy HDFC Large Cap?")["type"] == "refusal"


def test_performance_gets_factsheet():
    r = pipeline.answer("What are the 3 year returns of mid cap?")
    assert r["type"] == "performance" and "fact" in r["citation"]["url"]


def test_pii_rejected():
    assert pipeline.answer("my pan is ABCDE1234F")["type"] == "pii_rejected"


def test_ambiguous_scheme_asks_clarification():
    assert pipeline.answer("Minimum SIP?")["type"] == "clarify"


def test_out_of_corpus_is_no_result():
    assert pipeline.answer("How to download capital-gains statement?")["type"] == "no_result"


def test_output_cleaning_strips_reasoning_and_urls():
    out = generation.clean_output("<think>hmm</think>The exit load is **1%**. See https://x.com now")
    assert out == "The exit load is 1%. See now"
