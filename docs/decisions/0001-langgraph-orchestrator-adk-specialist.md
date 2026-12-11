# ADR 0001: LangGraph orchestrator, ADK specialist over A2A

**Status:** accepted

## Context
The workflow has fixed steps (guard, classify, retrieve, draft, check), branches (escalation), and a pause of unknown length for a human. Drafting replies is a distinct capability that a different team (customer communications) would own, tune and deploy on its own schedule.

## Options considered
1. **One LLM agent with tools** deciding its own steps. Flexible, but hard to guarantee that guardrails and human approval always run, which a regulated client requires.
2. **LangGraph for everything, in one service.** Deterministic flow, but couples drafting to the triage service's releases.
3. **LangGraph orchestrator plus a separately deployed drafting agent behind A2A.** The deterministic flow stays where compliance needs it, and drafting becomes a service with a published contract (the agent card).

## Decision
Option 3. The orchestrator is a LangGraph `StateGraph` with conditional edges and an `interrupt` for approval. The drafting specialist is a Google ADK agent served with `to_a2a`, called through the A2A client.

## Consequences
- Guardrails and approval cannot be skipped by model behaviour: they are edges in the graph.
- The specialist can change model or prompt without redeploying triage. It could also be replaced by any A2A compliant agent.
- An extra network hop adds latency. It measured in the low tens of milliseconds in local tests (offline mode); with a model behind it, generation time dominates.
- Two frameworks to know. This is acceptable because each sits behind a small interface (`Drafter`).

**Cost line:** no extra model calls compared with a single service; one extra service to run (about the cost of one small Cloud Run instance, which scales to zero).
