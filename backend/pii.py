"""Sri Lankan PII detection and masking, applied BEFORE any text is sent to Amazon Bedrock.

Detected entities are replaced with typed placeholders ([NIC_1], [PHONE_1], ...). The
placeholder -> original mapping stays in application memory only and is never logged or
sent to the foundation model.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# Order matters: longer / more specific patterns first.
PII_PATTERNS: list[tuple[str, re.Pattern]] = [
    ("EMAIL", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    # New NIC: 12 digits starting with birth year 19xx/20xx. Old NIC: 9 digits + V or X.
    ("NIC", re.compile(r"\b(?:(?:19|20)\d{10}|\d{9}[VvXx])\b")),
    # Mobile: 07X XXX XXXX, +94 7X XXX XXXX, 0094...; landline: 0XX XXX XXXX
    ("PHONE", re.compile(r"(?<!\d)(?:\+94|0094|0)\s?\d{2}[\s-]?\d{3}[\s-]?\d{4}(?!\d)")),
    # Sri Lankan vehicle plates, e.g. WP CAB-1234
    ("VEHICLE", re.compile(r"\b(?:WP|CP|SP|NP|EP|NW|NC|UP|SG)\s?[A-Z]{2,3}[-\s]?\d{4}\b")),
    # Honorific + capitalised name(s)
    ("NAME", re.compile(r"\b(?:Mr|Mrs|Ms|Miss|Dr|Rev|Ven|Prof)\.?\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2}")),
]


@dataclass
class MaskResult:
    original: str
    masked: str
    entities: dict[str, int] = field(default_factory=dict)
    mapping: dict[str, str] = field(default_factory=dict, repr=False)

    @property
    def pii_found(self) -> bool:
        return bool(self.entities)


def mask_pii(text: str) -> MaskResult:
    masked = text or ""
    counts: dict[str, int] = {}
    mapping: dict[str, str] = {}
    for kind, pattern in PII_PATTERNS:
        def _sub(m: re.Match, kind: str = kind) -> str:
            counts[kind] = counts.get(kind, 0) + 1
            token = f"[{kind}_{counts[kind]}]"
            mapping[token] = m.group(0)
            return token
        masked = pattern.sub(_sub, masked)
    return MaskResult(original=text, masked=masked, entities=counts, mapping=mapping)


def contains_pii(text: str) -> bool:
    return any(p.search(text or "") for _, p in PII_PATTERNS)
