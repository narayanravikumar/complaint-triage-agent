# ADR 0002: MCP for complaint data access

**Status:** accepted

## Context
The agent needs similar past complaints. Analysts also want to query the same data from Claude Desktop, and other teams' agents will need it later.

## Decision
Expose the complaints store through an MCP server with three read only tools: `search_complaints`, `get_complaint` and `product_stats`. The orchestrator is an MCP client. The same server runs over stdio (desktop tools) or streamable HTTP (services).

## Consequences
- One governed, read only interface instead of direct database access from every agent.
- Search is a simple TF-IDF style ranking over narratives: enough for a few thousand records, and easy to explain. Swap in vector search behind the same tool when the store grows. The tool contract does not change.
- Retrieved text is treated as untrusted and sanitised in the graph (see ADR 0003). One record in the sample data is deliberately poisoned to test this.

**Cost line:** no model calls; search runs in milliseconds on the sample data.
