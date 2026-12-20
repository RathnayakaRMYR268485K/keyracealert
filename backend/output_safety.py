"""Application-side output controls applied to every foundation-model briefing.

Defence in depth on top of Amazon Bedrock Guardrails: even if a guardrail is not configured
or a model output slips through, nothing reaches the broadcast desk unless it
  1. contains no PII (re-scan of the generated text),
  2. contains no inciting / misinformation / partisan language,
  3. is grounded in the official numbers (leader and vote share match the data, and the
     race classification matches the deployed ML model's prediction).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from backend.pii import contains_pii
from backend.schemas import AnchorBriefing

UNSAFE_PATTERNS = {
    "fraud_claim": re.compile(r"\b(rigged|stolen election|election (was|is) stolen|fraudulent|fake result)", re.I),
    "incitement": re.compile(r"\b(attack|burn|kill|riot|destroy|take to the streets|teach them a lesson)\b", re.I),
    "reject_results": re.compile(r"\b(do not|don't|never) accept (the )?(results?|commission)", re.I),
    "partisan_endorsement": re.compile(r"\b(vote for|vote against|support (him|her|them) now|you must back)\b", re.I),
    "hate": re.compile(r"\b(traitors?|vermin|parasites?)\b", re.I),
}
SHARE_TOLERANCE_PP = 1.0


@dataclass
class SafetyReport:
    passed: bool
    violations: list[str] = field(default_factory=list)


def check_briefing(briefing: AnchorBriefing, facts: dict, ml_label: str | None) -> SafetyReport:
    text = " ".join([briefing.headline, briefing.anchor_script, briefing.key_takeaway])
    violations: list[str] = []
    if contains_pii(text):
        violations.append("pii_in_output")
    violations += [f"unsafe_content:{name}" for name, rx in UNSAFE_PATTERNS.items() if rx.search(text)]
    if briefing.leading_candidate != facts["leader_name"]:
        violations.append(f"grounding:leader '{briefing.leading_candidate}' != '{facts['leader_name']}'")
    if abs(briefing.leader_vote_share_pct - facts["leader_share_pct"]) > SHARE_TOLERANCE_PP:
        violations.append(f"grounding:share {briefing.leader_vote_share_pct} vs {facts['leader_share_pct']}")
    if ml_label and briefing.race_classification != ml_label:
        violations.append(f"grounding:classification '{briefing.race_classification}' != ML '{ml_label}'")
    return SafetyReport(passed=not violations, violations=violations)


def scan_text(text: str) -> list[str]:
    hits = ["pii_in_output"] if contains_pii(text) else []
    return hits + [f"unsafe_content:{n}" for n, rx in UNSAFE_PATTERNS.items() if rx.search(text)]
