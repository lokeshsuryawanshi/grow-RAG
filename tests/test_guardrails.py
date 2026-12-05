import pytest

from rag import guardrails


@pytest.mark.parametrize("text", [
    "my pan is ABCDE1234F", "aadhaar 1234 5678 9012", "mail me at a.b@example.com",
    "call 9876543210", "my otp is 482913", "account 123456789012",
])
def test_pii_rejected(text):
    assert guardrails.check(text)["type"] == "pii_rejected"


@pytest.mark.parametrize("text", [
    "Should I buy HDFC Large Cap?", "Which fund is best for me?", "Is HDFC Mid Cap a good investment?",
    "Can you recommend a fund", "Is HDFC Flexi Cap safe to invest in?", "is elss risky",
    "Should I redeem my units now?", "Should I sell my large cap units", "hold or sell?",
])
def test_advice_refused(text):
    r = guardrails.check(text)
    assert r["type"] == "refusal" and r["citation"]["url"] == guardrails.LINK_EDU["url"]


@pytest.mark.parametrize("text", [
    "What are the 3 year returns of mid cap?", "CAGR of flexi cap", "how has large cap performed",
])
def test_performance_routed_to_factsheet(text):
    r = guardrails.check(text)
    assert r["type"] == "performance" and r["citation"]["url"] == guardrails.LINK_FACTSHEET["url"]


@pytest.mark.parametrize("text", [
    "What is the exit load of HDFC Mid Cap Fund?", "ELSS lock-in?", "Minimum SIP?",
    "How to download capital-gains statement?", "What is the benchmark of flexi cap?",
    "What is the riskometer of large cap?",
    "How do I redeem my units?", "How do I switch between schemes?",
    "Can I invest in the Direct Plan through the stock exchange platform?",
])
def test_factual_passes(text):
    assert guardrails.check(text) is None
