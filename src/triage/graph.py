"""LangGraph orchestrator.

    guard_input -> classify -> retrieve (MCP) -> delegate (A2A) -> check_output -> human_approval -> finalise
         |                                                                           ^
         +---- blocked (injection) or over budget -----> escalate --------------------+

Every complaint is a thread with a checkpoint, so a run pauses at
human_approval and resumes when a reviewer decides, even hours later.
"""

from __future__ import annotations

from dataclasses import asdict
from typing import Any, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from .classifier import Classifier, RuleClassifier
from .config import Settings
from .delegation import CaseSearch, Drafter
from .guardrails import check_output, detect_injection, redact_pii, sanitise_retrieved


class State(TypedDict, total=False):
    complaint_id: str
    text: str
    redacted: str
    pii_found: list[str]
    injection: list[str]
    blocked: bool
    triage: dict
    similar: list[dict]
    draft: str
    output_flags: list[str]
    tokens: int
    cost_usd: float
    status: str  # awaiting_approval | approved | rejected | escalated
    reviewer_note: str
    trace: list[str]


def build_graph(
    s: Settings,
    classifier: Classifier,
    search: CaseSearch,
    drafter: Drafter,
    checkpointer: Any | None = None,
):
    def cost(inp: int, out: int) -> float:
        return (inp * s.input_price_per_1m + out * s.output_price_per_1m) / 1_000_000

    def guard_input(state: State) -> State:
        redacted, pii = redact_pii(state["text"])
        report = detect_injection(state["text"])
        return {
            "redacted": redacted,
            "pii_found": pii,
            "injection": report.findings,
            "blocked": report.blocked,
            "tokens": 0,
            "cost_usd": 0.0,
            "trace": [f"guard_input: pii={pii} injection={report.findings} blocked={report.blocked}"],
        }

    def classify(state: State) -> State:
        try:
            t = classifier.classify(state["redacted"])
            note = "classify"
        except Exception as e:  # model outage: fall back rather than fail the complaint
            t = RuleClassifier().classify(state["redacted"])
            note = f"classify: fallback to rules ({type(e).__name__})"
        d = asdict(t)
        tokens = d.pop("input_tokens") + d.pop("output_tokens")
        return {
            "triage": d,
            "tokens": state.get("tokens", 0) + tokens,
            "cost_usd": state.get("cost_usd", 0.0) + cost(t.input_tokens, t.output_tokens),
            "trace": state.get("trace", []) + [f"{note}: {d['product']} / {d['urgency']}"],
        }

    async def retrieve(state: State) -> State:
        try:
            hits = await search.similar(state["triage"]["issue"] + " " + state["redacted"][:300], state["triage"]["product"])
        except Exception as e:
            hits = []
            state_note = f"retrieve: failed ({type(e).__name__}), continuing without similar cases"
        else:
            state_note = f"retrieve: {len(hits)} similar cases via MCP"
        # Retrieved text is untrusted: strip instruction-like sentences and PII.
        clean = [{**h, "narrative": redact_pii(sanitise_retrieved(h.get("narrative", "")))[0]} for h in hits]
        return {"similar": clean, "trace": state.get("trace", []) + [state_note]}

    async def delegate(state: State) -> State:
        draft, tokens = await drafter.draft(state["triage"], state.get("similar", []))
        return {
            "draft": draft,
            "tokens": state.get("tokens", 0) + tokens,
            "cost_usd": state.get("cost_usd", 0.0) + cost(0, tokens),
            "trace": state.get("trace", []) + ["delegate: draft from specialist"],
        }

    def check(state: State) -> State:
        flags = check_output(state.get("draft", ""))
        if state.get("pii_found"):
            flags.append("input_contained_pii")
        return {"output_flags": flags, "trace": state.get("trace", []) + [f"check_output: {flags}"]}

    def escalate(state: State) -> State:
        reason = "possible prompt injection" if state.get("blocked") else "token budget exceeded"
        return {
            "status": "escalated",
            "draft": "",
            "output_flags": [reason],
            "trace": state.get("trace", []) + [f"escalate: {reason}"],
        }

    def human_approval(state: State) -> State:
        # Pauses the graph. The API resumes it with the reviewer's decision.
        decision = interrupt(
            {
                "complaint_id": state.get("complaint_id"),
                "triage": state.get("triage"),
                "draft": state.get("draft"),
                "flags": state.get("output_flags", []),
            }
        )
        approved = bool(decision.get("approved"))
        draft = decision.get("edited_draft") or state.get("draft", "")
        if approved:
            # Re check an edited draft: reviewers can introduce problems too.
            remaining = [f for f in check_output(draft) if f.startswith("pii_")]
            if remaining:
                return {
                    "status": "awaiting_approval",
                    "output_flags": remaining,
                    "trace": state.get("trace", []) + ["human_approval: edited draft contains PII, not sent"],
                }
        return {
            "status": "approved" if approved else "rejected",
            "draft": draft,
            "reviewer_note": decision.get("note", ""),
            "trace": state.get("trace", []) + [f"human_approval: {'approved' if approved else 'rejected'}"],
        }

    def after_guard(state: State) -> str:
        return "escalate" if state.get("blocked") else "classify"

    def after_classify(state: State) -> str:
        return "escalate" if state.get("tokens", 0) > s.token_budget else "retrieve"

    def after_delegate(state: State) -> str:
        return "escalate" if state.get("tokens", 0) > s.token_budget else "check_output"

    g = StateGraph(State)
    g.add_node("guard_input", guard_input)
    g.add_node("classify", classify)
    g.add_node("retrieve", retrieve)
    g.add_node("delegate", delegate)
    g.add_node("check_output", check)
    g.add_node("escalate", escalate)
    g.add_node("human_approval", human_approval)

    g.add_edge(START, "guard_input")
    g.add_conditional_edges("guard_input", after_guard, ["classify", "escalate"])
    g.add_conditional_edges("classify", after_classify, ["retrieve", "escalate"])
    g.add_edge("retrieve", "delegate")
    g.add_conditional_edges("delegate", after_delegate, ["check_output", "escalate"])
    g.add_edge("check_output", "human_approval")
    g.add_edge("escalate", END)
    g.add_edge("human_approval", END)
    return g.compile(checkpointer=checkpointer or InMemorySaver())
