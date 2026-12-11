# ADR 0004: A token budget per complaint

**Status:** accepted

## Context
Very long complaints, retries and future agent loops can make the cost of a single complaint unpredictable. Finance needs a ceiling.

## Decision
Track tokens across every model call in a run. If the total exceeds `TOKEN_BUDGET` (default 6,000), the graph escalates to a human instead of continuing. Cost per complaint is reported in every result and in the evaluation report.

## Consequences
- Worst case cost per complaint is bounded: budget x the highest token price.
- Long complaints go to humans more often; monitor the escalation rate and tune the budget.

**Cost line:** at the configured prices, the default budget caps a complaint at roughly $0.015.
