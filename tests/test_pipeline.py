import re

import pytest

from rag import generation, pipeline


@pytest.fixture(autouse=True)
def no_llm(monkeypatch):
    """Tests must not need a Groq key or network: force the extractive fallback."""
    def boom(*a, **k):
        raise generation.MissingKeyError()
        yield
    monkeypatch.setattr(generation, "stream_llm", boom)


def test_instant_fact_answer_format():
    r = pipeline.answer("What is the lock-in period of HDFC ELSS Tax Saver Fund?")
    assert r["type"] == "answer" and "3 years" in r["answer"]
    assert r["citation"]["url"].startswith("https://www.hdfcfund.com/")
    assert r["last_updated"] == "01 Dec 2026"
    assert len(re.split(r"(?<=[.!?])\s+", r["answer"])) <= 3
    assert "http" not in r["answer"]


def test_scheme_specific_values():
    assert "0.99" in pipeline.answer("expense ratio of large cap")["answer"]
    assert "0.74" in pipeline.answer("expense ratio of flexi cap")["answer"]
    assert "MIDCAP 150" in pipeline.answer("benchmark of mid cap")["answer"]


def test_followup_uses_remembered_scheme():
    r = pipeline.answer("and the exit load?", last_scheme="elss")
    assert r["type"] == "answer" and "Nil" in r["answer"]


def test_ambiguous_scheme_asks_with_choices():
    r = pipeline.answer("Minimum SIP?")
    assert r["type"] == "clarify" and len(r["choices"]) == 4


def test_comparison_has_a_link_per_scheme():
    r = pipeline.answer("Compare the expense ratio of large cap and mid cap")
    assert r["type"] == "comparison" and len(r["rows"]) == 2 and all(x["url"] for x in r["rows"])


def test_advice_performance_pii_short_circuit():
    assert pipeline.answer("Should I buy HDFC Large Cap Fund?")["type"] == "refusal"
    assert pipeline.answer("What returns did mid cap give?")["type"] == "performance"
    assert pipeline.answer("my pan is ABCDE1234F")["type"] == "pii_rejected"


def test_off_topic_gets_a_friendly_scope_reply():
    r = pipeline.answer("Who won the cricket world cup?")
    assert r["type"] == "off_topic" and r["citation"] is None and len(r["suggestions"]) == 3


def test_fund_question_not_in_documents_is_no_result(monkeypatch):
    def not_found(*a, **k):
        yield generation.NOT_FOUND
    monkeypatch.setattr(generation, "stream_llm", not_found)
    r = pipeline.answer("Does HDFC have a branch in Pune?")
    assert r["type"] == "no_result" and r["citation"] and len(r["suggestions"]) == 3


def test_output_cleaning_strips_reasoning_and_urls():
    out = generation.clean_output("<think>hmm</think>The exit load is **1%**. See https://x.com now")
    assert out == "The exit load is 1%. See now"
