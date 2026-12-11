# Architecture

## Components

1. **Triage API** (`triage.api`, FastAPI). Starts a LangGraph run per complaint and resumes it when a reviewer decides.
2. **Orchestrator** (`triage.graph`, LangGraph). Nodes:
   - `guard_input`: redact PII, detect injection
   - `classify`: Gemini structured output, or rules offline
   - `retrieve`: MCP `search_complaints`, then sanitise the results
   - `delegate`: A2A call to the specialist
   - `check_output`: policy checks on the draft
   - `human_approval`: `interrupt`, waits for the reviewer
   - `escalate`: blocked input or over budget
3. **Complaints MCP server** (`triage.mcp_server`). Read only tools over the complaints store, over stdio or streamable HTTP.
4. **Drafting specialist** (`triage.specialist`). An ADK agent exposed with `to_a2a`. It publishes an agent card at `/.well-known/agent-card.json`.

## Request flow

```
POST /complaints
  -> guard_input -> classify -> retrieve (MCP) -> delegate (A2A) -> check_output -> human_approval [pause]
POST /complaints/{id}/decision
  -> human_approval [resume] -> approved | rejected
```

## Trust boundaries

| Input | Trust | Handling |
|---|---|---|
| Complaint text | Untrusted | PII redacted before any model; injection detection; wrapped as data in prompts |
| Retrieved past complaints | Untrusted | Instruction-like sentences removed, PII redacted |
| Specialist draft | Untrusted until checked | Output policy checks, then human approval |
| Reviewer edits | Trusted user, still checked | PII check on edited drafts before sending |

## State and persistence

Each complaint is a LangGraph thread keyed by complaint id. The default `InMemorySaver` suits a demo. Production should use a persistent checkpointer, so paused cases survive restarts and every step is auditable.
