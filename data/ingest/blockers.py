"""Map free-text failure reasons onto contract blocker kinds by keyword."""

from __future__ import annotations

import re

# Order matters: first matching kind wins.
_KIND_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("battery", ("battery", "batteries", "charge", "charging", "power consumption")),
    ("law", ("regulat", "legal", "lawsuit", "licen", "compliance", "fda", "faa", "ban")),
    ("compute", ("compute", "processor", "latency", "gpu", "cpu", "bandwidth")),
    ("cost", ("cost", "price", "pricing", "expensive", "margin", "burn", "cash", "funding", "capital")),
    ("demand", ("demand", "no market", "market need", "customers", "users", "adoption", "interest")),
    ("distribution", ("distribution", "competition", "competitor", "channel", "marketing", "retail", "outcompeted")),
    ("tech", ("technology", "technical", "product", "hardware", "software", "reliab", "engineering")),
)


def classify_reason(text: str) -> str:
    lowered = text.lower()
    for kind, keywords in _KIND_KEYWORDS:
        for word in keywords:
            if re.search(rf"\b{re.escape(word)}", lowered):
                return kind
    return "other"
