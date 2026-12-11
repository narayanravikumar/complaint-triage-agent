from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

PRODUCTS = ["credit_card", "mortgage", "bank_account", "personal_loan", "debt_collection", "credit_report"]
URGENCY = ["low", "medium", "high"]


@dataclass(frozen=True)
class Settings:
    # "mock" runs fully offline with rule based components; "real" uses Gemini.
    llm_mode: str = field(default_factory=lambda: os.environ.get("LLM_MODE", "mock"))
    model: str = field(default_factory=lambda: os.environ.get("TRIAGE_MODEL", "gemini-3.5-flash"))
    # Hard ceiling on tokens per complaint across every model call in the run.
    token_budget: int = field(default_factory=lambda: int(os.environ.get("TOKEN_BUDGET", "6000")))
    # A2A specialist. Empty means call the drafting logic in process (tests, local dev).
    specialist_url: str = field(default_factory=lambda: os.environ.get("SPECIALIST_URL", ""))
    complaints_path: Path = field(default_factory=lambda: Path(os.environ.get("COMPLAINTS_PATH", "data/complaints.sample.jsonl")))
    # Approximate USD prices per 1M tokens for cost reporting. Verify before quoting.
    input_price_per_1m: float = 0.30
    output_price_per_1m: float = 2.50


def settings() -> Settings:
    return Settings()
