import os

# Tests run fully offline: rule based classifier, in process MCP server,
# in process drafter (unless a test starts the A2A specialist itself).
os.environ.setdefault("LLM_MODE", "mock")
os.environ.setdefault("MCP_INPROCESS", "1")
os.environ.pop("SPECIALIST_URL", None)
