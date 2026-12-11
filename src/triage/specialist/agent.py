"""The response drafting specialist, built with Google ADK.

- Real mode: an ADK LlmAgent on Gemini.
- Offline mode: an ADK BaseAgent that uses the template drafter, so the A2A
  round trip can be tested without an API key.
"""

from __future__ import annotations

from collections.abc import AsyncGenerator

from google.adk.agents import BaseAgent, LlmAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event
from google.genai import types

from ..config import Settings
from .drafting import INSTRUCTION, decode_request, offline_draft

NAME = "response_drafter"
DESCRIPTION = "Drafts a first reply to a triaged customer complaint, for human approval."


class OfflineDrafter(BaseAgent):
    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        text = ""
        if ctx.user_content and ctx.user_content.parts:
            text = "".join(p.text or "" for p in ctx.user_content.parts)
        draft = offline_draft(decode_request(text))
        yield Event(
            author=self.name,
            invocation_id=ctx.invocation_id,
            content=types.Content(role="model", parts=[types.Part(text=draft)]),
        )


def build_specialist(s: Settings) -> BaseAgent:
    if s.llm_mode == "real":
        return LlmAgent(
            name=NAME,
            description=DESCRIPTION,
            model=s.model,
            instruction=INSTRUCTION,
            generate_content_config=types.GenerateContentConfig(temperature=0.3, max_output_tokens=400),
        )
    return OfflineDrafter(name=NAME, description=DESCRIPTION)
