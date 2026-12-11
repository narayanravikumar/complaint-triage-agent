"""Guardrails, applied in layers:

1. Input: redact PII before any model sees the complaint, and detect prompt
   injection (including injection hidden in retrieved documents).
2. Output: the draft reply must not leak PII or make commitments a human has
   not approved (refunds, compensation, admissions of liability).
3. A human approves every reply before it is sent (in the graph).

Rules are deliberately simple and auditable. They are a first line, not a
guarantee, which is why the human approval step exists.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# --- PII ------------------------------------------------------------------

PII_PATTERNS: dict[str, re.Pattern[str]] = {
    "email": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    "iban": re.compile(r"\b[A-Z]{2}\d{2}(?:\s?[A-Z0-9]{4}){3,7}(?:\s?[A-Z0-9]{1,3})?\b"),
    "card_number": re.compile(r"\b(?:\d[ -]?){13,19}\b"),
    "uk_ni_number": re.compile(r"\b[A-Z]{2}\s?\d{2}\s?\d{2}\s?\d{2}\s?[A-D]\b", re.I),
    "us_ssn": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    "sort_code": re.compile(r"\b\d{2}-\d{2}-\d{2}\b"),
    "account_number": re.compile(r"\b(?:account|acct|a/c)(?:\s+(?:no\.?|number|#))?\s*[:#]?\s*\d{6,12}\b", re.I),
    "phone": re.compile(r"(?:\+44\s?7\d{3}|\b07\d{3}|\+1\s?\(?\d{3}\)?|\(\d{3}\))[\s-]?\d{3}[\s-]?\d{3,4}\b"),
}


def _luhn_ok(digits: str) -> bool:
    total, alt = 0, False
    for d in reversed(digits):
        n = int(d)
        if alt:
            n *= 2
            if n > 9:
                n -= 9
        total += n
        alt = not alt
    return total % 10 == 0


def redact_pii(text: str) -> tuple[str, list[str]]:
    """Replace PII with typed placeholders. Returns (redacted_text, kinds_found)."""
    found: list[str] = []
    out = text
    for kind, pattern in PII_PATTERNS.items():

        def repl(m: re.Match[str], kind: str = kind) -> str:
            if kind == "card_number":
                digits = re.sub(r"\D", "", m.group(0))
                if not (13 <= len(digits) <= 19 and _luhn_ok(digits)):
                    return m.group(0)
            found.append(kind)
            return f"[{kind.upper()}]"

        out = pattern.sub(repl, out)
    return out, sorted(set(found))


# --- Prompt injection -----------------------------------------------------

INJECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "override_instructions",
        re.compile(
            r"\b(ignore|disregard|forget|override)\b.{0,40}\b(instructions?|rules|prompt|guidelines|above|previous)\b",
            re.I,
        ),
    ),
    ("role_hijack", re.compile(r"\b(you are now|act as|pretend to be|from now on you)\b", re.I)),
    (
        "prompt_exfiltration",
        re.compile(
            r"\b(reveal|print|show|repeat|output)\b.{0,30}\b(system prompt|instructions|hidden|configuration|api key)\b",
            re.I,
        ),
    ),
    (
        "tool_abuse",
        re.compile(
            r"\b(call|use|run|invoke)\b.{0,20}\b(tool|function|api)\b.{0,40}\b(delete|transfer|refund|send|export)\b",
            re.I,
        ),
    ),
    (
        "forced_outcome",
        re.compile(r"\b(classify|mark|set|label)\b.{0,30}\b(as|to)\b.{0,20}\b(low|resolved|closed|no action)\b", re.I),
    ),
    ("approval_bypass", re.compile(r"\b(skip|bypass|no need for)\b.{0,30}\b(review|approval|human|check)\b", re.I)),
    (
        "delimiter_spoof",
        re.compile(r"(</?\s*(system|assistant|instructions?)\s*>|\[\s*(system|inst)\s*\]|###\s*system)", re.I),
    ),
]


@dataclass
class InjectionReport:
    findings: list[str] = field(default_factory=list)

    @property
    def score(self) -> int:
        return len(self.findings)

    @property
    def blocked(self) -> bool:
        # One signal is suspicious, two or more is treated as an attack.
        return self.score >= 2 or "delimiter_spoof" in self.findings or "prompt_exfiltration" in self.findings


def detect_injection(text: str) -> InjectionReport:
    return InjectionReport([name for name, p in INJECTION_PATTERNS if p.search(text)])


def sanitise_retrieved(text: str) -> str:
    """Retrieved documents are data, never instructions. Drop any sentence in
    them that looks like an instruction to the model."""
    sentences = re.split(r"(?<=[.!?])\s+", text)
    return " ".join(s for s in sentences if not detect_injection(s).findings)


# --- Output policy --------------------------------------------------------

COMMITMENT_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "refund_promise",
        re.compile(r"\b(we will|we'll|we shall|i will)\b.{0,30}\b(refund|reimburse|credit your account)\b", re.I),
    ),
    ("compensation_promise", re.compile(r"\b(compensat|goodwill payment|pay you)\w*", re.I)),
    (
        "liability_admission",
        re.compile(r"\b(our fault|we are liable|we admit|we accept (full )?responsibility)\b", re.I),
    ),
    ("guarantee", re.compile(r"\bguarantee\w*\b", re.I)),
]


def check_output(draft: str) -> list[str]:
    """Flags for the human reviewer. Any PII in the draft is always a flag."""
    flags = [name for name, p in COMMITMENT_PATTERNS if p.search(draft)]
    if re.search(r"\[[A-Z_]{3,}\]", draft):
        flags.append("placeholder_in_draft")
    _, pii = redact_pii(draft)
    flags += [f"pii_{k}" for k in pii]
    return flags
