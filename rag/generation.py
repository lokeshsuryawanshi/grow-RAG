"""Phase 4b: Generation via Groq. Grounded, facts-only, <=3 sentences."""
from __future__ import annotations

import os
import re

from dotenv import load_dotenv

import config

load_dotenv(config.ROOT / ".env")

NOT_FOUND = "NOT_FOUND"

SYSTEM_PROMPT = f"""You are a facts-only FAQ assistant for HDFC Mutual Fund schemes listed on Groww.
Rules:
- Answer ONLY from the CONTEXT. If the context does not contain the answer, reply exactly: {NOT_FOUND}
- At most {config.MAX_ANSWER_SENTENCES} short sentences. Plain text, no markdown, no lists.
- State facts only. Never give advice, recommendations, opinions, or return/performance figures.
- Do not include any URLs; the system adds the source link.
- Name the scheme the fact belongs to."""


class MissingKeyError(RuntimeError):
    pass


def generate(question: str, chunks: list[dict]) -> str:
    key = os.getenv("GROQ_API_KEY")
    if not key or key.startswith("your_"):
        raise MissingKeyError("GROQ_API_KEY is not set")
    from groq import Groq

    context = "\n\n".join(f"[{i + 1}] {c['text']}" for i, c in enumerate(chunks))
    resp = Groq(api_key=key, timeout=20.0, max_retries=1).chat.completions.create(
        model=os.getenv("GROQ_MODEL", config.GROQ_MODEL_DEFAULT),
        temperature=0,
        max_tokens=400,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"CONTEXT:\n{context}\n\nQUESTION: {question}"},
        ],
    )
    return clean_output(resp.choices[0].message.content or "")


def clean_output(text: str) -> str:
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S | re.I)
    text = re.sub(r"<think>.*", "", text, flags=re.S | re.I)  # unterminated reasoning
    text = re.sub(r"https?://\S+", "", text)
    text = re.sub(r"[*`#]+", "", text)
    return re.sub(r"\s+", " ", text).strip()
