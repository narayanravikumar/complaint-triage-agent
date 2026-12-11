# ADR 0003: Layered guardrails with mandatory human approval

**Status:** accepted

## Context
Complaints contain personal data and are written by the public, so they can contain prompt injection, either directly or inside past complaints the agent retrieves. A regulated firm cannot send a reply that promises redress or leaks personal data.

## Decision
Four layers:
1. **Before the model:** redact PII (email, phone, card numbers with a Luhn check, sort code, account number, IBAN, NI number, SSN). Detect injection patterns; two or more signals, or any delimiter spoofing or prompt exfiltration attempt, escalate the complaint to a human without drafting.
2. **Retrieved data:** remove instruction-like sentences and PII from similar cases before they reach the drafter.
3. **After the model:** flag promises of refunds or compensation, admissions of liability, guarantees, PII and placeholders in the draft.
4. **Human approval:** every draft waits at a LangGraph `interrupt`. Edited drafts are checked again for PII before they can be sent.

## Consequences
- Rules are auditable and cheap, but not exhaustive. Layer 4 exists because rules will miss things.
- The attack suite (20 cases) includes benign text with trigger words ("ignore", "act quickly"), so false alarms are measured too.
- A model based injection classifier could be added at layer 1 if the attack suite shows gaps on real data.

**Cost line:** guardrails add no model calls and under a millisecond per complaint; human review time is the real cost, and the triage and draft are designed to reduce it.
