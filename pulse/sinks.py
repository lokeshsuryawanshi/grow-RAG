"""The two outward actions of the workflow, and the guard that stops them running without an approval.

    append_to_notes(entry, entry_id)         add the weekly entry to a notes document
    create_email_draft(subject, body, to)    create an email DRAFT (there is no code anywhere that sends mail)

Where they write is chosen by PULSE_SINK:
    file     (default) a markdown notes file and .eml drafts under PULSE_OUTPUT_DIR (outputs/ locally, /tmp on Vercel)
    webhook  POST the action as JSON to PULSE_WEBHOOK_URL, e.g. a Zapier or Make "catch hook" that appends to a
             Google Doc or Notion page and creates a Gmail draft

Both tools demand an approval token: an HMAC, made with a secret only the approving code holds, over the tool name and
the exact arguments. A tool call without a valid token is refused, so an agent that merely finds these tools cannot use them.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import urllib.request
from email.message import EmailMessage
from pathlib import Path

import config

ON_VERCEL = bool(os.getenv("VERCEL"))


def output_dir() -> Path:
    return Path(os.getenv("PULSE_OUTPUT_DIR") or ("/tmp/pulse-outputs" if ON_VERCEL else config.ROOT / "outputs"))


def shown(path: Path) -> str:
    """A path for display: relative to the repo when it is inside it, else just the file name (no local directory names)."""
    try:
        return str(path.relative_to(config.ROOT))
    except ValueError:
        return f".../{path.name}"


def canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def token_for(tool: str, args: dict, secret: str) -> str:
    return hmac.new(secret.encode(), (tool + canonical(args)).encode(), hashlib.sha256).hexdigest()


def authorize(tool: str, args: dict, approval: str) -> None:
    secret = os.getenv("PULSE_APPROVAL_SECRET", "")
    if not secret or not approval or not hmac.compare_digest(approval, token_for(tool, args, secret)):
        raise PermissionError(f"{tool}: refused, no valid human approval for these exact arguments")


def sink_name() -> str:
    return os.getenv("PULSE_SINK", "file").lower()


# ------------------------------------------------------------------ rendering

def render_entry(entry: dict, entry_id: str) -> str:
    """The notes-document entry: readable text first, then the exact record as JSON."""
    lines = [f"## Weekly Product Pulse and fee clarification: {entry['date']}", f"<!-- entry:{entry_id} -->", "",
             "**Top themes:** " + "; ".join(entry["top_themes"]), "", f"**Identified fee issue:** {entry['identified_fee_issue']}", "",
             "### Weekly pulse", "", "```text", entry["weekly_pulse"], "```", "", "### Explanation (support snippet)", ""]
    lines += [f"- {b}" for b in entry["explanation_bullets"]]
    lines += ["", "**Sources:** " + ", ".join(entry["source_links"]), "", "```json", json.dumps(entry, ensure_ascii=False, indent=2), "```", "", "---", ""]
    return "\n".join(lines)


def _post(payload: dict) -> dict:
    url = os.getenv("PULSE_WEBHOOK_URL", "")
    if not url:
        raise RuntimeError("PULSE_SINK=webhook but PULSE_WEBHOOK_URL is not set")
    req = urllib.request.Request(url, data=canonical(payload).encode(), headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=15) as r:
        return {"http_status": r.status}


# ------------------------------------------------------------------ the tools

def append_to_notes(entry: dict, entry_id: str, approval: str = "") -> dict:
    authorize("append_to_notes", {"entry": entry, "entry_id": entry_id}, approval)
    if sink_name() == "webhook":
        return {"status": "sent_to_webhook", "target": "webhook", **_post({"action": "append_to_notes", "entry_id": entry_id, "entry": entry,
                                                                           "markdown": render_entry(entry, entry_id)})}
    path = output_dir() / "weekly_pulse_log.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    marker = f"<!-- entry:{entry_id} -->"
    if path.exists() and marker in path.read_text(encoding="utf-8"):
        return {"status": "already_logged", "target": shown(path), "entry_id": entry_id}
    if not path.exists():
        path.write_text("# Weekly Product Pulse log\n\nEntries are appended here after approval.\n\n", encoding="utf-8")
    with open(path, "a", encoding="utf-8") as f:
        f.write(render_entry(entry, entry_id))
    return {"status": "appended", "target": shown(path), "entry_id": entry_id}


def create_email_draft(subject: str, body: str, to: str = "", approval: str = "") -> dict:
    authorize("create_email_draft", {"subject": subject, "body": body, "to": to}, approval)
    if sink_name() == "webhook":
        return {"status": "draft_requested", "target": "webhook", **_post({"action": "create_email_draft", "subject": subject, "body": body, "to": to})}
    msg = EmailMessage()
    msg["Subject"] = subject
    if to:
        msg["To"] = to
    msg["X-Unsent"] = "1"        # mail apps open an .eml with this header as an unsent draft
    msg.set_content(body)
    name = re.sub(r"[^a-z0-9]+", "-", subject.lower()).strip("-")[:60] + "-" + hashlib.sha1((subject + body).encode()).hexdigest()[:8] + ".eml"
    path = output_dir() / "drafts" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    existed = path.exists()
    path.write_bytes(msg.as_bytes())
    return {"status": "draft_exists" if existed else "draft_created", "target": shown(path), "sent": False}
