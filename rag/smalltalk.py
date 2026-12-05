"""Small talk and scope handling, so the assistant feels like a person and not a search box.

    "hi"                      -> greeting that says what it can do, with example questions
    "hi, exit load of mid cap" -> the greeting is dropped and the question is answered
    "thanks" / "bye" / "who are you" / "what can you do" / "ok" ...
    anything that has nothing to do with mutual funds -> a friendly "outside my scope" reply

Runs before retrieval, so none of it costs an LLM call. No user text is stored.
"""
from __future__ import annotations

import random
import re

SUGGESTION_POOL = [
    "What is the exit load of HDFC Mid Cap Fund?",
    "What is the lock-in period of HDFC ELSS Tax Saver Fund?",
    "Compare the expense ratio of Large Cap and Mid Cap",
    "What is the minimum SIP for HDFC Flexi Cap Fund?",
    "What does the SEBI riskometer mean?",
    "What is a Direct Plan?",
    "How do I download my capital-gains statement?",
    "What are cut-off times in a mutual fund?",
    "What is the benchmark of HDFC Large Cap Fund?",
]

_GREETING = (r"hi+|hello+|hey+|heya|hiya|hullo|yo|hola|namaste|namaskar|greetings|gm|good\s+(?:morning|afternoon|evening|day)")
_FILLER = r"there|team|bot|assistant|everyone|everybody|friend|buddy|sir|madam|mam|ma'am|all|guys|dear"
_LEADING = re.compile(rf"^\s*(?:(?:{_GREETING})\b(?:\s+(?:{_FILLER})\b)*)[\s,.!:;-]*", re.I)

# Whole-message patterns, matched against the normalised text (lower case, letters and digits only).
_KINDS: list[tuple[str, re.Pattern]] = [
    ("thanks", re.compile(r"(?:ok(?:ay)? )?(?:thanks|thank you|thankyou|thx|tysm|ty|many thanks|cheers|much appreciated|appreciate it)\b.*")),
    ("bye", re.compile(r"(?:ok(?:ay)? )?(?:bye|goodbye|good bye|bye bye|see you|see ya|cya|take care|talk later|good night|gn)(?: .*)?")),
    ("identity", re.compile(
        r"(?:who|what) (?:are|r) (?:you|u)(?: exactly)?|who (?:made|built|created|developed|owns) (?:you|this)(?: bot)?|"
        r"(?:what is|what s|whats) your name|your name|are (?:you|u) (?:a |an )?(?:bot|robot|ai|human|real|real person|person|chatgpt|gpt|claude)|"
        r"introduce yourself|tell me about yourself")),
    ("help", re.compile(
        r"help(?: me)?|can you help(?: me)?|what can you do|what do you do|what can i ask(?: you)?|what can you help (?:me )?with|"
        r"how (?:does|do) (?:this|it|you) work|how can you help(?: me)?|how to use(?: this)?|what should i ask|"
        r"what (?:questions|things) can i ask|what are you for|what is this(?: for| site| app| website)?|options|menu")),
    ("howareyou", re.compile(r"how are (?:you|u)(?: doing| today)?|how r u|how s it going|how is it going|what s up|whats up|sup|how do you do")),
    ("vague", re.compile(
        r"(?:i )?(?:want|wanna|would like|need|d like|like) to (?:know|ask|learn|find out|understand)(?: something| more| a thing)?"
        r"(?: about (?:hdfc(?: amc| mutual funds?| mf| funds?| schemes?)?|mutual funds?|your funds?|the funds?|funds?|schemes?))?|"
        r"(?:tell|teach) me (?:something )?about (?:hdfc(?: amc| mutual funds?| mf| funds?| schemes?)?|mutual funds?|your funds?|the funds?)|"
        r"(?:i )?(?:have|got) (?:a |some )?questions?(?: about (?:hdfc(?: mutual funds?| mf| funds?)?|mutual funds?|funds?))?|"
        r"can i ask(?: you)?(?: a| some)? questions?|i (?:have a )?doubt|"
        r"hdfc(?: amc| mutual funds?| mf| funds?| schemes?)?|mutual funds?|hdfc info(?:rmation)?|about hdfc(?: mutual funds?| mf)?")),
    ("ack", re.compile(
        r"ok(?:ay)?|okk+|k|kk|cool|nice|great|awesome|got it|fine|alright|all right|sure|yes|yeah|yep|yup|no|nope|hmm+|oh|i see|"
        r"understood|perfect|good|wow|haha+|lol|oh ok(?:ay)?|ok cool|makes sense|noted")),
]

# Mutual-fund vocabulary. A question with none of this and no scheme name is outside the assistant's scope.
_TOPIC = re.compile(
    r"hdfc|mutual|\bfunds?\b|scheme|\bsips?\b|\bnav\b|\bamc\b|sebi|amfi|kyc|folio|\bunits?\b|redeem|redemption|switch|\bstp\b|\bswp\b|"
    r"elss|lock[- ]?in|exit[- ]?load|entry[- ]?load|expense|riskometer|risk[- ]?o[- ]?meter|benchmark|direct plan|regular plan|plans?\b|"
    r"cut[- ]?off|statement|capital[- ]?gains?|dividend|idcw|nominee|lump ?sum|invest\w*|portfolio|equity|debt|\btax\w*|mid ?cap|"
    r"large ?cap|flexi ?cap|small ?cap|cams|mfcentral|mf central|distributor|demat|stamp duty|factsheet|fact sheet|\betf\b|index|"
    r"regulat\w*|\bpan\b|aadhaar|mandate|nach|autopay|e-?mandate|nri|fatca|"
    r"fund manager|aum|\bter\b|brokerage|load\b|account|transaction|purchase|withdraw\w*|payout|risk\w*|"
    r"minimum sip|lump ?sum|holdings?|allotment",
    re.I,
)


def _norm(text: str) -> str:
    t = text.lower().replace("’", "'")
    t = re.sub(r"[^a-z0-9' ]+", " ", t).replace("'", " ")
    return re.sub(r"\s+", " ", t).strip()


def strip_greeting(text: str) -> tuple[bool, str]:
    """('hi, what is the exit load?') -> (True, 'what is the exit load?'). ('hi') -> (True, '')."""
    m = _LEADING.match(text)
    if not m:
        return False, text.strip()
    return True, text[m.end():].strip()


def _pick(n: int = 3) -> list[str]:
    return random.sample(SUGGESTION_POOL, n)


SCOPE = ("I can look up facts about HDFC Large Cap, Flexi Cap, ELSS Tax Saver and Mid Cap: expense ratio, exit load, minimum SIP, "
         "lock-in, riskometer and benchmark. I can also explain basics like Direct plans, cut-off times and account statements, "
         "always with the official source.")

_REPLIES = {
    "greeting": ("Hi, I'm the Fund FAQ assistant", f"{SCOPE} What would you like to know?"),
    "vague": ("Sure, what would you like to know?", f"{SCOPE} Ask in your own words, or tap one of these."),
    "howareyou": ("Doing well, thank you", "Ready to help with HDFC Mutual Fund questions. What would you like to know?"),
    "thanks": ("You're welcome", "Happy to help. Anything else about HDFC Mutual Fund schemes? Here are a few ideas."),
    "ack": ("Got it", "Anything else you'd like to know about HDFC Mutual Fund schemes?"),
    "bye": ("Bye for now", "Come back any time you have a question about HDFC Mutual Fund schemes."),
    "identity": ("I'm the Fund FAQ assistant",
                 "I answer factual questions about HDFC Mutual Fund schemes from official HDFC, SEBI and AMFI documents, and I always "
                 "show the source. I'm an unofficial helper: I don't give investment advice and I'm not affiliated with HDFC Mutual Fund."),
    "help": ("Here's what I can do", f"{SCOPE} I don't give investment advice or comment on returns."),
}


def reply(kind: str) -> dict:
    title, text = _REPLIES[kind]
    return {"type": "smalltalk", "title": title, "answer": text, "citation": None, "last_updated": None,
            "suggestions": [] if kind == "bye" else _pick()}


def match(text: str) -> dict | None:
    """A ready-made reply if the whole message is small talk, else None."""
    greeted, rest = strip_greeting(text)
    if greeted and not rest:
        return reply("greeting")
    n = _norm(rest if greeted else text)
    if not n or len(n.split()) > 12:
        return None
    for kind, rx in _KINDS:
        if rx.fullmatch(n):
            return reply(kind)
    return None


def on_topic(text: str) -> bool:
    return bool(_TOPIC.search(text))


def off_topic_reply() -> dict:
    return {"type": "off_topic", "title": "That's outside what I cover",
            "answer": "I'm built for facts about HDFC Mutual Fund schemes (Large Cap, Flexi Cap, ELSS Tax Saver and Mid Cap) "
                      "and mutual fund basics, so I can't help with that one. Here is the kind of thing you can ask me.",
            "citation": None, "last_updated": None, "suggestions": _pick()}


def not_found_reply() -> dict:
    return {"type": "no_result", "title": "I couldn't find that in my documents",
            "answer": "That isn't covered by the official HDFC, SEBI and AMFI documents I use, and I won't guess. "
                      "Try rephrasing it, or ask about one of these. The link below has general investor information.",
            "suggestions": _pick()}
