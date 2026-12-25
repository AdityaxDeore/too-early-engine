"""Per-request accounting: budget cap, call records, cost panel."""

from __future__ import annotations

import threading
from dataclasses import dataclass

from .models import CostPanel, ModelUsage


class BudgetExceeded(Exception):
    """Raised before a call that would push spend past the request budget."""


@dataclass(frozen=True)
class CallRecord:
    task: str
    provider: str
    model: str
    tier: str
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0
    latency_ms: int = 0
    ok: bool = True
    cache_hit: bool = False
    saved_usd: float = 0.0
    price_known: bool = True
    error: str | None = None


class RunMeter:
    def __init__(self, budget_usd: float) -> None:
        self.budget_usd = budget_usd
        self.records: list[CallRecord] = []
        self._lock = threading.Lock()

    @property
    def spent_usd(self) -> float:
        return sum(r.cost_usd for r in self.records)

    def check(self, estimated_cost: float) -> None:
        if self.spent_usd + estimated_cost > self.budget_usd + 1e-12:
            raise BudgetExceeded(
                f"estimated ${estimated_cost:.4f} would exceed budget ${self.budget_usd:.4f} "
                f"(spent ${self.spent_usd:.4f})"
            )

    def add(self, record: CallRecord) -> None:
        with self._lock:
            self.records.append(record)

    def for_task(self, task: str) -> tuple[int, float]:
        rows = [r for r in self.records if r.task == task]
        return sum(r.tokens_in + r.tokens_out for r in rows), sum(r.cost_usd for r in rows)

    def cost_panel(self, latency_ms: int, extra_cache_hits: int = 0) -> CostPanel:
        usage: dict[tuple[str, str], ModelUsage] = {}
        for r in self.records:
            if r.cache_hit or (not r.ok and r.tokens_in == 0):
                continue
            key = (r.model, r.tier)
            row = usage.setdefault(key, ModelUsage(name=r.model, tier=r.tier))  # type: ignore[arg-type]
            row.tokens_in += r.tokens_in
            row.tokens_out += r.tokens_out
            row.cost_usd = round(row.cost_usd + r.cost_usd, 6)
        return CostPanel(
            models=list(usage.values()),
            total_cost_usd=round(self.spent_usd, 6),
            saved_usd=round(sum(r.saved_usd for r in self.records), 6),
            cache_hits=sum(1 for r in self.records if r.cache_hit) + extra_cache_hits,
            latency_ms=latency_ms,
        )
