"""Model price table. CONFIG, not fact: verify against provider pricing pages.

Prices are USD per million tokens, dated by `as_of`. Override or extend with
PRICE_TABLE_JSON (inline JSON or a path) shaped like
{"model-id": {"input": 1.0, "output": 5.0, "as_of": "YYYY-MM-DD", "source": "url"}}.
Unpriced models are charged at a conservative ceiling so the budget cap can
only over-count, never under-count.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Price:
    input_per_mtok: float
    output_per_mtok: float
    as_of: str
    source: str


# Each row carries its own date: the day the figure was last checked.
ANTHROPIC_AS_OF = "2026-11-03"
GEMINI_AS_OF = "2026-12-27"  # verified by web search of Dec-2026 listings citing the official page
OPENAI_AS_OF = "2025-10-01"  # STALE: not re-verified; check _OPENAI before relying on gpt-4o* costs
TABLE_AS_OF = ANTHROPIC_AS_OF  # local/ceiling rows: date the table was last reviewed
_ANTHROPIC = "https://www.anthropic.com/pricing"
_OPENAI = "https://openai.com/api/pricing/"
_GEMINI = "https://ai.google.dev/gemini-api/docs/pricing"

DEFAULT_PRICES: dict[str, Price] = {
    # claude-haiku-5-5 rate applies to prompts up to 100K tokens (router prompts are far smaller).
    "claude-haiku-5-5": Price(0.10, 0.50, ANTHROPIC_AS_OF, _ANTHROPIC),
    "claude-sonnet-5-5": Price(2.00, 10.00, ANTHROPIC_AS_OF, _ANTHROPIC),
    # STALE rows (OPENAI_AS_OF): not re-verified in the latest pass.
    "gpt-4o-mini": Price(0.15, 0.60, OPENAI_AS_OF, _OPENAI),
    "gpt-4o": Price(2.50, 10.00, OPENAI_AS_OF, _OPENAI),
    "gemini-2.5-flash": Price(0.30, 2.50, GEMINI_AS_OF, _GEMINI),
    # gemini-2.5-pro rate applies to prompts up to 200K tokens (router prompts are far smaller);
    # longer prompts bill higher, so reroute or override via PRICE_TABLE_JSON for those.
    "gemini-2.5-pro": Price(1.25, 10.00, GEMINI_AS_OF, _GEMINI),
    "demo-extractive": Price(0.0, 0.0, TABLE_AS_OF, "local deterministic extractor"),
}
CEILING = Price(15.00, 75.00, TABLE_AS_OF, "conservative ceiling for unpriced models")
LOCAL = Price(0.0, 0.0, TABLE_AS_OF, "local model (ollama)")


class PriceTable:
    def __init__(self, overrides: str | None = None) -> None:
        self.prices = dict(DEFAULT_PRICES)
        if overrides:
            self.prices.update(_parse_overrides(overrides))

    def lookup(self, provider: str, model: str) -> tuple[Price, bool]:
        """Return (price, known). Local providers are free; unknown models get CEILING."""
        if provider == "ollama":
            return LOCAL, True
        price = self.prices.get(f"{provider}/{model}") or self.prices.get(model)
        return (price, True) if price else (CEILING, False)

    def cost(self, provider: str, model: str, tokens_in: int, tokens_out: int) -> float:
        price, _ = self.lookup(provider, model)
        return (tokens_in * price.input_per_mtok + tokens_out * price.output_per_mtok) / 1_000_000


def _parse_overrides(raw: str) -> dict[str, Price]:
    text = raw.strip()
    if not text.startswith("{"):
        text = Path(text).read_text(encoding="utf-8")
    data = json.loads(text)
    return {
        model: Price(float(p["input"]), float(p["output"]), str(p.get("as_of", "unknown")), str(p.get("source", "config")))
        for model, p in data.items()
    }
