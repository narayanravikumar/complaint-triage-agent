"""How the orchestrator reaches its helpers: the MCP complaints server and
the A2A drafting specialist. Both sit behind small interfaces so tests can run
in process and production can run them as separate services."""

from __future__ import annotations

import json
from typing import Any, Protocol

from mcp import Client

from .config import Settings
from .specialist.drafting import decode_request, encode_request, offline_draft


class CaseSearch(Protocol):
    async def similar(self, query: str, product: str | None, limit: int = 3) -> list[dict]: ...


class MCPCaseSearch:
    """Calls the complaints MCP server. `target` is an MCPServer instance (in
    process), a URL (streamable HTTP) or StdioServerParameters."""

    def __init__(self, target: Any):
        self.target = target

    async def similar(self, query: str, product: str | None, limit: int = 3) -> list[dict]:
        async with Client(self.target) as client:
            r = await client.call_tool("search_complaints", {"query": query, "product": product, "limit": limit})
        if r.is_error:
            return []
        if r.structured_content is not None:
            data = r.structured_content
            if isinstance(data, dict) and "result" in data:
                data = data["result"]
            return list(data) if isinstance(data, list) else []
        out: list[dict] = []
        for block in r.content:
            text = getattr(block, "text", None)
            if text:
                parsed = json.loads(text)
                out.extend(parsed if isinstance(parsed, list) else [parsed])
        return out


class Drafter(Protocol):
    async def draft(self, triage: dict, similar: list[dict]) -> tuple[str, int]: ...


class LocalDrafter:
    """In process drafting, used when no A2A specialist URL is configured."""

    async def draft(self, triage: dict, similar: list[dict]) -> tuple[str, int]:
        return offline_draft(decode_request(encode_request(triage, similar))), 0


class A2ADrafter:
    """Delegates drafting to the ADK specialist over the A2A protocol."""

    def __init__(self, url: str):
        self.url = url

    async def draft(self, triage: dict, similar: list[dict]) -> tuple[str, int]:
        from a2a.client import create_client
        from a2a.helpers import get_stream_response_text, new_text_message
        from a2a.types import SendMessageRequest

        client = await create_client(self.url)
        texts: list[str] = []
        async for resp in client.send_message(SendMessageRequest(message=new_text_message(encode_request(triage, similar)))):
            if resp.HasField("artifact_update"):
                texts.append(get_stream_response_text(resp))
            elif resp.HasField("message"):
                texts.append(get_stream_response_text(resp))
        draft = next((t for t in reversed(texts) if t.strip()), "")
        # Token usage is reported by the specialist's own telemetry; estimate here for the budget.
        return draft, len(draft) // 4


def build_drafter(s: Settings) -> Drafter:
    return A2ADrafter(s.specialist_url) if s.specialist_url else LocalDrafter()
