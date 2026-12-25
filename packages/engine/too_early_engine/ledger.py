"""Shared structured blocker ledger + cross-idea evidence reuse."""

from __future__ import annotations

import threading
from dataclasses import dataclass, field

from .models import Blocker, Evidence


@dataclass
class LedgerEntry:
    attempt_id: str
    attempt_name: str
    attempt_year: int | None
    kind: str
    detail: str
    quote: str | None
    status: str = "unknown"
    evidence: Evidence | None = None
    metric: str | None = None
    rule: str = ""

    def fact_line(self) -> str:
        ev = f" | {self.evidence.metric}={self.evidence.value} as of {self.evidence.as_of}" if self.evidence else ""
        year = f" ({self.attempt_year})" if self.attempt_year else ""
        return f"{self.attempt_name}{year} | {self.kind} | {self.detail} | status={self.status}{ev}"


@dataclass
class BlockerLedger:
    """Small structured facts shared by agents instead of long messages."""

    entries: list[LedgerEntry] = field(default_factory=list)

    def add(self, entry: LedgerEntry) -> None:
        self.entries.append(entry)

    def counts(self) -> dict[str, int]:
        out = {"cleared": 0, "almost": 0, "still_blocked": 0, "unknown": 0}
        for e in self.entries:
            out[e.status] = out.get(e.status, 0) + 1
        return out

    def disagreement(self) -> bool:
        """Same blocker kind judged both cleared and still blocked across attempts."""
        by_kind: dict[str, set[str]] = {}
        for e in self.entries:
            by_kind.setdefault(e.kind, set()).add(e.status)
        return any({"cleared", "still_blocked"} <= s for s in by_kind.values())

    def facts(self) -> str:
        return "\n".join(e.fact_line() for e in self.entries)

    def to_blockers(self) -> list[Blocker]:
        return [
            Blocker(
                kind=e.kind,  # type: ignore[arg-type]
                detail=e.detail,
                quote=e.quote,
                attempt_name=e.attempt_name,
                status=e.status,  # type: ignore[arg-type]
                evidence=e.evidence,
            )
            for e in self.entries
        ]


class EvidenceCache:
    """Reuse a checked (metric, attempt-year) status across ideas until the corpus changes."""

    def __init__(self) -> None:
        self._data: dict[tuple[str, str, int | None], tuple[str, Evidence | None, str]] = {}
        self._lock = threading.Lock()

    def get(self, fingerprint: str, metric: str, year: int | None) -> tuple[str, Evidence | None, str] | None:
        with self._lock:
            return self._data.get((fingerprint, metric, year))

    def put(self, fingerprint: str, metric: str, year: int | None, value: tuple[str, Evidence | None, str]) -> None:
        with self._lock:
            self._data[(fingerprint, metric, year)] = value
