"""The approval gate between the generated outputs and the two MCP actions.

    prepare(result)                  what WOULD be done, shown to the person; nothing is executed
    approve(result, digest, ...)     executes only if the digest matches what was shown and the person approved
    reject(result, digest)           records the decision; nothing is executed

Every decision, approve or reject, is appended to approvals.jsonl. The actions run through an MCP client talking to
pulse/mcp_server.py over stdio; if MCP cannot start in the current environment the same guarded functions are called
directly, and the response says so.
"""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import logging
import os
import secrets
import sys
from datetime import datetime, timezone

import config
from pulse import sinks

log = logging.getLogger("pulse.actions")

# Only this module mints approval tokens. The secret is shared with the MCP subprocess through its environment.
_SECRET = os.getenv("PULSE_APPROVAL_SECRET") or secrets.token_hex(32)
os.environ["PULSE_APPROVAL_SECRET"] = _SECRET


def requires_key() -> bool:
    """A real sink (webhook) can touch someone's actual documents and inbox, so it also needs the approver key."""
    return sinks.sink_name() != "file"


def _args(result: dict) -> dict[str, dict]:
    rec = result["record"]
    entry_id = hashlib.sha256(sinks.canonical(rec).encode()).hexdigest()[:12]
    return {"append_to_notes": {"entry": rec, "entry_id": entry_id},
            "create_email_draft": {"subject": result["email"]["subject"], "body": result["email"]["body"], "to": os.getenv("PULSE_EMAIL_TO", "")}}


def digest(result: dict) -> str:
    return hashlib.sha256(sinks.canonical(_args(result)).encode()).hexdigest()


def prepare(result: dict) -> dict:
    a = _args(result)
    return {
        "digest": digest(result), "sink": sinks.sink_name(), "requires_approver_key": requires_key(),
        "actions": [
            {"tool": "append_to_notes", "title": "Append to Notes/Doc", "arguments": a["append_to_notes"],
             "preview": sinks.render_entry(a["append_to_notes"]["entry"], a["append_to_notes"]["entry_id"])},
            {"tool": "create_email_draft", "title": "Create email draft (not sent)", "arguments": a["create_email_draft"],
             "preview": f"To: {a['create_email_draft']['to'] or '(left blank)'}\nSubject: {a['create_email_draft']['subject']}\n\n{a['create_email_draft']['body']}"},
        ],
    }


def audit(decision: str, dg: str, extra: dict | None = None) -> None:
    try:
        path = sinks.output_dir() / "approvals.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "decision": decision, "digest": dg,
                                "sink": sinks.sink_name(), **(extra or {})}) + "\n")
    except OSError:
        log.exception("could not write the approval log")


async def _via_mcp(calls: list[tuple[str, dict]]) -> list[dict]:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    env = {k: v for k, v in os.environ.items() if k.startswith("PULSE_") or k in ("PATH", "HOME", "VERCEL", "TMPDIR", "LANG")}
    env["PYTHONPATH"] = str(config.ROOT)
    params = StdioServerParameters(command=sys.executable, args=["-m", "pulse.mcp_server"], env=env, cwd=str(config.ROOT))
    out = []
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            for name, args in calls:
                res = await session.call_tool(name, args)
                text = "".join(getattr(c, "text", "") for c in res.content)
                if res.is_error:
                    raise RuntimeError(text or f"{name} failed")
                out.append(json.loads(text) if text.strip().startswith("{") else {"status": text})
    return out


def _direct(calls: list[tuple[str, dict]]) -> list[dict]:
    return [getattr(sinks, name)(**args) for name, args in calls]


async def approve(result: dict, dg: str, approver_key: str | None = None) -> dict:
    if not hmac.compare_digest(dg or "", digest(result)):
        audit("refused_stale", dg or "")
        raise ValueError("The outputs changed since you reviewed them. Reload the page and review again.")
    if requires_key():
        expected = os.getenv("PULSE_APPROVER_KEY", "")
        if not expected or not hmac.compare_digest(approver_key or "", expected):
            audit("refused_key", dg)
            raise PermissionError("A valid approver key is required for this destination.")
    a = _args(result)
    calls = [(name, {**args, "approval": sinks.token_for(name, args, _SECRET)}) for name, args in a.items()]
    transport, note = "mcp-stdio", None
    try:
        if os.getenv("PULSE_TRANSPORT", "mcp") == "direct":
            raise RuntimeError("PULSE_TRANSPORT=direct")
        results = await asyncio.wait_for(_via_mcp(calls), timeout=45)
    except Exception as e:   # MCP could not start or answer: use the same guarded functions in-process, and say so
        log.warning("MCP transport failed (%s); calling the tools directly", e)
        transport, note = "direct", f"MCP transport unavailable here ({type(e).__name__}); the same approval-guarded functions were called directly."
        results = _direct(calls)
    audit("approved", dg, {"transport": transport, "statuses": [r.get("status") for r in results]})
    return {"approved": True, "transport": transport, "note": note,
            "results": [{"tool": name, **r} for (name, _), r in zip(calls, results)]}


def reject(result: dict, dg: str) -> dict:
    audit("rejected", dg or "")
    return {"approved": False, "message": "Rejected. Nothing was saved and no draft was created."}
