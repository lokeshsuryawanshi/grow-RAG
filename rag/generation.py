"""Phase 4b: Generation via Groq (streaming). Grounded, facts-only, <=3 sentences."""
from __future__ import annotations

import logging
import os
import re
from typing import Iterator

from dotenv import load_dotenv

import config

load_dotenv(config.ROOT / ".env")

log = logging.getLogger("rag.generation")
NOT_FOUND = "NOT_FOUND"

SYSTEM_PROMPT = f"""You are a facts-only FAQ assistant for HDFC Mutual Fund schemes (Direct plans).
Rules:
- Answer ONLY from the CONTEXT below. If the context does not clearly contain the answer, reply exactly: {NOT_FOUND}
- At most {config.MAX_ANSWER_SENTENCES} short sentences. Plain text only: no markdown, no lists, no headings.
- State facts only. Never give advice, recommendations or opinions, and never quote returns or performance figures.
- Name the scheme the fact belongs to. Use the amounts and wording from the context.
- Do not include URLs or mention "the context" or "the document".
- Begin your reply with the number of the single passage that best supports it, in square brackets, for example: [2] The minimum SIP is ...
  (If the answer is not in the context, reply only {NOT_FOUND} with no number.)"""


class MissingKeyError(RuntimeError):
    pass


def model_name() -> str:
    return os.getenv("LLM_MODEL", config.LLM_MODEL_DEFAULT)


def _extra(model: str) -> dict:
    if "gpt-oss" in model:
        return {"reasoning_effort": "low"}
    if "qwen" in model:
        return {"reasoning_effort": "none"}
    return {}


def _client():
    key = os.getenv("GROQ_API_KEY")
    if not key or key.startswith("your_"):
        raise MissingKeyError("GROQ_API_KEY is not set")
    from groq import Groq

    # max_retries=0: on a rate limit (429) switch to the fallback model at once instead of waiting for a retry
    return Groq(api_key=key, timeout=20.0, max_retries=0)


def build_messages(question: str, chunks: list[dict]) -> list[dict]:
    context = "\n\n".join(f"[{i + 1}] ({c['scheme_name']}, {c['doc_type']}) {c['text']}" for i, c in enumerate(chunks))
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"CONTEXT:\n{context}\n\nQUESTION: {question}"},
    ]


def stream_llm(question: str, chunks: list[dict], model: str | None = None) -> Iterator[str]:
    """Yield text deltas. Reasoning ("<think>") output is filtered out."""
    model = model or model_name()
    client = _client()
    msgs = build_messages(question, chunks)
    resp = None
    for m in dict.fromkeys([model, config.LLM_FALLBACK_MODEL]):  # primary, then fallback
        kwargs = dict(model=m, temperature=0, max_tokens=220, stream=True, messages=msgs)
        try:
            try:
                resp = client.chat.completions.create(**kwargs, **_extra(m))
            except Exception as e:  # model rejects reasoning_effort: retry plain
                if "reasoning" not in str(e).lower():
                    raise
                resp = client.chat.completions.create(**kwargs)
            break
        except Exception as e:
            log.warning("model %s failed (%s)", m, type(e).__name__)
    if resp is None:
        raise RuntimeError("no LLM model available")
    in_think = False
    buf = ""
    for part in resp:
        piece = (part.choices[0].delta.content or "") if part.choices else ""
        if not piece:
            continue
        buf += piece
        out = ""
        while buf:
            if in_think:
                j = buf.find("</think>")
                if j < 0:
                    buf = ""  # swallow reasoning
                    break
                buf, in_think = buf[j + 8 :], False
            else:
                i = buf.find("<think>")
                if i < 0:
                    # keep a possible partial tag at the end
                    keep = 0
                    for n in range(1, 7):
                        if buf.endswith("<think>"[:n]):
                            keep = n
                    out, buf = out + buf[: len(buf) - keep], buf[len(buf) - keep :]
                    break
                out, buf, in_think = out + buf[:i], buf[i + 7 :], True
        if out:
            yield out
    if buf and not in_think:
        yield buf


def clean_output(text: str) -> str:
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S | re.I)
    text = re.sub(r"<think>.*", "", text, flags=re.S | re.I)
    text = re.sub(r"https?://\S+", "", text)
    text = re.sub(r"[*`#]+", "", text)
    return re.sub(r"\s+", " ", text).strip()
