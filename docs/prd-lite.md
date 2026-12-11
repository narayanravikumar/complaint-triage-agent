# PRD lite: complaint triage for a retail bank

## Situation
A bank's complaints team reads every incoming complaint by hand to decide which product it concerns, how urgent it is, and who should reply. Urgent cases (fraud, repossession, vulnerable customers) wait in the same queue as minor ones. First replies are written from scratch and vary in tone and accuracy. The bank is regulated, so every reply must be accurate, must not make unapproved commitments, and complaint handling deadlines must be met.

## Problem
Triage is slow and inconsistent, urgent cases are found late, and there is no audit trail of why a complaint was routed the way it was.

## Users
- Complaint handlers: review and send replies.
- Team leads: watch urgent cases and service level agreements.
- Compliance: needs assurance that nothing is sent without review, and that personal data is protected.

## Scope
- Classify product, summarise the issue and set urgency.
- Find similar past complaints to inform the reply.
- Draft a first reply for a handler to approve, edit or reject.
- Escalate suspected manipulation (prompt injection) straight to a human.

## Non goals
- Sending replies automatically. A human always approves.
- Deciding redress or compensation.

## Success measures
- High urgency recall of at least 95% on the client's labelled set (missing an urgent case is the costly error).
- Product accuracy of at least 90%.
- Zero drafts with promises, liability admissions or personal data reaching a customer.
- Handler time per complaint down by [X]% (measured in a pilot).
- Cost per complaint under the agreed budget.

## Constraints
- Personal data must be redacted before any model call.
- Retrieved past complaints are untrusted input.
- Every decision is traceable (the trace and checkpoint per complaint).

## Risks and mitigations
| Risk | Mitigation |
|---|---|
| Prompt injection in complaints or past records | Detection, sanitising of retrieved text, escalation, human approval |
| Model outage | Rule based fallback classifier |
| Runaway cost | Per complaint token budget with escalation |
| Drift in quality | Evaluation suite with CI gates; re run on every prompt or model change |
