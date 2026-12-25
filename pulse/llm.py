"""Small JSON-returning wrapper over the Groq client the FAQ assistant already uses.

Used only by the offline pulse run. Reviews are untrusted text, so every caller puts them in a delimited data block,
and every result is validated in code (limits, quotes, numbers) before it is used.
"""
from __future__ import annotations

import json
import logging
import re
import time

import config
from rag import generation

log = logging.getLogger("pulse.llm")


class LLMError(RuntimeError):
    pass


DISABLED = False   # set True to run the whole pipeline on its templates, with no model calls (tests, offline runs)
_tripped = False   # set after the model has failed for good in this run, so later steps do not each wait it out


def reset() -> None:
    global _tripped
    _tripped = False


def _parse(text: str) -> dict:
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S | re.I)
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("no JSON object in reply")
    return json.loads(m.group(0))


def complete_json(system: str, user: str, max_tokens: int = 900, attempts: int = 4) -> dict:
    """Ask for a JSON object. Tries the main model, then the fallback; waits and retries on rate limits."""
    global _tripped
    if DISABLED or _tripped:
        raise LLMError("LLM disabled" if DISABLED else "LLM unavailable earlier in this run")
    try:
        client = generation._client()
    except generation.MissingKeyError as e:
        raise LLMError(str(e)) from e
    models = list(dict.fromkeys([generation.model_name(), config.LLM_FALLBACK_MODEL]))
    last: Exception | None = None
    for attempt in range(attempts):
        for m in models:
            try:
                kw = dict(model=m, temperature=0, max_tokens=max_tokens,
                          messages=[{"role": "system", "content": system}, {"role": "user", "content": user}])
                try:
                    resp = client.chat.completions.create(**kw, **generation._extra(m))
                except Exception as e:
                    if "reasoning" not in str(e).lower():
                        raise
                    resp = client.chat.completions.create(**kw)
                return _parse(resp.choices[0].message.content or "")
            except Exception as e:   # rate limit, bad JSON, timeout: try the next model, then wait
                last = e
                log.warning("LLM %s failed: %s", m, type(e).__name__)
        time.sleep(4 * (attempt + 1))
    _tripped = True
    raise LLMError(f"LLM unavailable after {attempts} attempts: {type(last).__name__}")
