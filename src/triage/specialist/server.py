"""Serve the ADK specialist as an A2A agent.

    uvicorn triage.specialist.server:app --port 8002

The agent card is published at /.well-known/agent-card.json, so any A2A
client can discover what the agent does and how to call it.
"""

from __future__ import annotations

import os

from google.adk.a2a.utils.agent_to_a2a import to_a2a

from ..config import settings
from .agent import build_specialist

app = to_a2a(
    build_specialist(settings()),
    host=os.environ.get("SPECIALIST_PUBLIC_HOST", "localhost"),
    port=int(os.environ.get("SPECIALIST_PUBLIC_PORT", os.environ.get("PORT", "8002"))),
    protocol=os.environ.get("SPECIALIST_PUBLIC_PROTOCOL", "http"),
)
