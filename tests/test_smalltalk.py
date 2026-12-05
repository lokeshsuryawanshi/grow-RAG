import pytest

from rag import generation, pipeline, smalltalk


@pytest.fixture(autouse=True)
def no_llm(monkeypatch):
    def boom(*a, **k):
        raise generation.MissingKeyError()
        yield
    monkeypatch.setattr(generation, "stream_llm", boom)


@pytest.mark.parametrize("text", ["hi", "Hello!", "hey there", "Good morning", "namaste", "HIII", "hi bot"])
def test_greetings_get_a_welcome_with_examples(text):
    r = pipeline.answer(text)
    assert r["type"] == "smalltalk" and r["suggestions"] and r["citation"] is None
    assert "What would you like to know" in r["answer"]


def test_greeting_followed_by_a_question_just_answers_it():
    r = pipeline.answer("hi, what is the exit load of HDFC Mid Cap Fund?")
    assert r["type"] == "answer" and "1%" in r["answer"]


@pytest.mark.parametrize("text,title", [
    ("thanks", "You're welcome"), ("thank you so much!", "You're welcome"), ("bye", "Bye for now"),
    ("who are you?", "I'm the Fund FAQ assistant"), ("what can you do", "Here's what I can do"),
    ("help", "Here's what I can do"), ("how are you", "Doing well, thank you"), ("ok", "Got it"),
    ("i want to know about hdfc", "Sure, what would you like to know?"),
])
def test_other_small_talk(text, title):
    r = pipeline.stream(text)
    meta = next(r)
    assert meta["type"] == "smalltalk" and meta["title"] == title


def test_bye_has_no_suggestions():
    assert pipeline.answer("bye")["suggestions"] == []


@pytest.mark.parametrize("text", [
    "What's the weather in Mumbai?", "tell me a joke", "capital of France", "write a python script", "best pizza near me",
])
def test_off_topic_is_recognised(text):
    assert pipeline.answer(text)["type"] == "off_topic"


@pytest.mark.parametrize("text", [
    "What is the exit load of HDFC Mid Cap Fund?", "how do I download my statement", "what is NAV", "Direct plan vs regular plan",
])
def test_fund_questions_are_not_small_talk_or_off_topic(text):
    assert pipeline.answer(text)["type"] not in ("smalltalk", "off_topic")


def test_pii_in_a_greeting_is_still_rejected():
    assert pipeline.answer("hi my pan is ABCDE1234F")["type"] == "pii_rejected"


def test_advice_after_a_greeting_is_still_refused():
    assert pipeline.answer("hey, should I buy HDFC Large Cap Fund?")["type"] == "refusal"


def test_topic_vocabulary():
    assert smalltalk.on_topic("what is the lock-in") and not smalltalk.on_topic("who won the match")
