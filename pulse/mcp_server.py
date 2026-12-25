"""MCP server for the weekly pulse workflow: two write tools, both refused unless a human approval token is supplied.

    .venv/bin/python -m pulse.mcp_server          # speaks MCP over stdio

The web app starts this as a subprocess and calls the tools only after the person has clicked Approve (pulse/actions.py).
Run on its own, without PULSE_APPROVAL_SECRET set, it refuses every write.
"""
from __future__ import annotations

from mcp.server.mcpserver import MCPServer

from pulse import sinks

server = MCPServer(
    "fund-faq-pulse",
    instructions="Two write tools for the weekly product pulse. Each needs an `approval` token that is only issued after a person "
                 "approved the exact arguments. Never try to call them without one. create_email_draft only creates a draft; it never sends.",
)


@server.tool()
def append_to_notes(entry: dict, entry_id: str, approval: str = "") -> dict:
    """Append the weekly pulse entry (date, top_themes, weekly_pulse, identified_fee_issue, explanation_bullets, source_links) to the notes document."""
    return sinks.append_to_notes(entry, entry_id, approval)


@server.tool()
def create_email_draft(subject: str, body: str, to: str = "", approval: str = "") -> dict:
    """Create an email draft with the weekly pulse and the fee explanation. The draft is not sent."""
    return sinks.create_email_draft(subject, body, to, approval)


if __name__ == "__main__":
    server.run(transport="stdio")
