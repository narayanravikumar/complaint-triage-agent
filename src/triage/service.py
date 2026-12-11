"""Wires the components together and exposes start / decide operations."""

from __future__ import annotations

import os
import sys
import uuid
from typing import Any

from langgraph.types import Command
from mcp import StdioServerParameters

from .classifier import build_classifier
from .config import Settings, settings
from .delegation import MCPCaseSearch, build_drafter
from .graph import build_graph


def mcp_target(s: Settings) -> Any:
    """MCP_URL set: connect over streamable HTTP. Otherwise launch the server
    over stdio, exactly as Claude Desktop would. MCP_INPROCESS=1 connects in
    process (tests)."""
    if os.environ.get("MCP_URL"):
        return os.environ["MCP_URL"]
    if os.environ.get("MCP_INPROCESS") == "1":
        from .mcp_server import server

        return server
    return StdioServerParameters(
        command=sys.executable,
        args=["-m", "triage.mcp_server"],
        env={**os.environ, "COMPLAINTS_PATH": str(s.complaints_path)},
    )


class TriageService:
    def __init__(self, s: Settings | None = None):
        self.s = s or settings()
        self.graph = build_graph(self.s, build_classifier(self.s), MCPCaseSearch(mcp_target(self.s)), build_drafter(self.s))

    def _config(self, thread_id: str) -> dict:
        return {"configurable": {"thread_id": thread_id}}

    async def start(self, text: str, complaint_id: str | None = None) -> dict:
        cid = complaint_id or f"c-{uuid.uuid4().hex[:8]}"
        out = await self.graph.ainvoke({"complaint_id": cid, "text": text}, self._config(cid))
        if "__interrupt__" in out:
            out["status"] = "awaiting_approval"
        return self._public(cid, out)

    async def decide(self, complaint_id: str, approved: bool, edited_draft: str = "", note: str = "") -> dict:
        out = await self.graph.ainvoke(
            Command(resume={"approved": approved, "edited_draft": edited_draft, "note": note}),
            self._config(complaint_id),
        )
        return self._public(complaint_id, out)

    async def get(self, complaint_id: str) -> dict | None:
        snap = await self.graph.aget_state(self._config(complaint_id))
        if not snap.values:
            return None
        values = dict(snap.values)
        if snap.next and "status" not in values:
            values["status"] = "awaiting_approval"
        return self._public(complaint_id, values)

    @staticmethod
    def _public(cid: str, v: dict) -> dict:
        return {
            "complaint_id": cid,
            "status": v.get("status", "awaiting_approval"),
            "redacted_text": v.get("redacted", ""),
            "pii_found": v.get("pii_found", []),
            "injection": v.get("injection", []),
            "triage": v.get("triage"),
            "similar": v.get("similar", []),
            "draft": v.get("draft", ""),
            "flags": v.get("output_flags", []),
            "tokens": v.get("tokens", 0),
            "cost_usd": round(v.get("cost_usd", 0.0), 6),
            "trace": v.get("trace", []),
        }
