"""Load seed corpus (data/seed/*.json) or fall back to the built-in demo set."""

from __future__ import annotations

import hashlib
import json
import logging
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .citations import is_source_url
from .config import repo_root
from .demo_data import BUILTIN_ATTEMPTS, BUILTIN_METRICS
from .models import ATTEMPT_TYPES, BLOCKER_KINDS, OUTCOMES, TrendMetric

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class SeedBlocker:
    kind: str
    detail: str
    quote: str | None


@dataclass(frozen=True)
class SeedAttempt:
    id: str
    name: str
    year: int | None
    type: str
    outcome: str
    summary: str
    idea_tags: tuple[str, ...]
    blockers: tuple[SeedBlocker, ...]
    source_url: str
    source_title: str
    source_text: str | None = None

    def search_text(self) -> str:
        parts = [self.name, " ".join(self.idea_tags), self.summary]
        parts += [f"{b.kind}: {b.detail}" for b in self.blockers]
        if self.source_text:
            parts.append(self.source_text)
        return ". ".join(p for p in parts if p)


@dataclass(frozen=True)
class SeedMetric:
    metric: str
    value: float | int | str
    unit: str
    as_of: str
    source_url: str
    kinds: tuple[str, ...] = ()
    keywords: tuple[str, ...] = ()  # idea-tag phrases this metric speaks to (domain gate)
    detail_terms: tuple[str, ...] = ()  # if set, the blocker text must mention one of these
    threshold: float | None = None
    higher_is_better: bool = True
    history: tuple[tuple[str, float], ...] = ()

    def to_trend(self) -> TrendMetric:
        return TrendMetric(
            metric=self.metric, value=self.value, unit=self.unit, as_of=self.as_of, source_url=self.source_url
        )


@dataclass(frozen=True)
class Corpus:
    attempts: tuple[SeedAttempt, ...]
    metrics: tuple[SeedMetric, ...]
    origin: str  # "seed" | "builtin" | "custom"
    fingerprint: str

    def attempt(self, attempt_id: str) -> SeedAttempt | None:
        return next((a for a in self.attempts if a.id == attempt_id), None)


def _str(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _year(value: Any) -> int | None:
    try:
        year = int(value)
    except (TypeError, ValueError):
        return None
    return year if 1800 <= year <= 2100 else None


def _float_or_none(value: Any) -> float | None:
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _tuple_str(value: Any) -> tuple[str, ...]:
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list):
        return ()
    return tuple(v.strip() for v in value if isinstance(v, str) and v.strip())


def _slug(name: str, index: int) -> str:
    base = "".join(c if c.isalnum() else "-" for c in name.lower()).strip("-")
    return f"{base or 'attempt'}-{index}"


def parse_attempts(rows: Iterable[Any]) -> tuple[SeedAttempt, ...]:
    out: list[SeedAttempt] = []
    for i, row in enumerate(rows):
        if not isinstance(row, dict):
            continue
        name, url = _str(row.get("name")), _str(row.get("source_url"))
        kind = _str(row.get("type"))
        if not name or not is_source_url(url) or kind not in ATTEMPT_TYPES:
            log.warning("seed attempt %s dropped: missing name/source_url/type", i)
            continue
        blockers = []
        for b in row.get("blockers") or []:
            if not isinstance(b, dict) or not _str(b.get("detail")):
                continue
            bkind = _str(b.get("kind"))
            quote = b.get("quote")
            blockers.append(
                SeedBlocker(
                    kind=bkind if bkind in BLOCKER_KINDS else "other",
                    detail=_str(b.get("detail")),
                    quote=quote.strip() if isinstance(quote, str) and quote.strip() else None,
                )
            )
        outcome = _str(row.get("outcome"))
        out.append(
            SeedAttempt(
                id=_str(row.get("id")) or _slug(name, i),
                name=name,
                year=_year(row.get("year")),
                type=kind,
                outcome=outcome if outcome in OUTCOMES else "unknown",
                summary=_str(row.get("summary")),
                idea_tags=_tuple_str(row.get("idea_tags")),
                blockers=tuple(blockers),
                source_url=url,
                source_title=_str(row.get("source_title")) or name,
                source_text=_str(row.get("source_text")) or None,
            )
        )
    return tuple(out)


def parse_metrics(rows: Iterable[Any]) -> tuple[SeedMetric, ...]:
    out: list[SeedMetric] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        name = _str(row.get("metric")) or _str(row.get("name"))
        url, as_of, value = _str(row.get("source_url")), _str(row.get("as_of")), row.get("value")
        if not name or not is_source_url(url) or not as_of or value is None or isinstance(value, bool):
            continue
        kinds = _tuple_str(row.get("kinds") or row.get("blocker_kinds") or row.get("kind"))
        history = []
        for point in row.get("history") or []:
            if isinstance(point, dict) and (v := _float_or_none(point.get("value"))) is not None:
                history.append((_str(point.get("as_of")), v))
        out.append(
            SeedMetric(
                metric=name,
                value=value if isinstance(value, (int, float, str)) else str(value),
                unit=_str(row.get("unit")),
                as_of=as_of,
                source_url=url,
                kinds=tuple(k for k in kinds if k in BLOCKER_KINDS),
                keywords=_tuple_str(row.get("keywords") or row.get("tags")),
                detail_terms=_tuple_str(row.get("detail_terms")),
                threshold=_float_or_none(row.get("threshold")),
                higher_is_better=bool(row.get("higher_is_better", True)),
                history=tuple(history),
            )
        )
    return tuple(out)


def _fingerprint(*payloads: Any) -> str:
    blob = json.dumps(payloads, sort_keys=True, default=str).encode()
    return hashlib.sha256(blob).hexdigest()[:16]


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        log.warning("could not read %s: %s", path, exc)
        return None


def build_corpus(attempt_rows: list[Any], metric_rows: list[Any], origin: str) -> Corpus:
    return Corpus(
        attempts=parse_attempts(attempt_rows),
        metrics=parse_metrics(metric_rows),
        origin=origin,
        fingerprint=_fingerprint(attempt_rows, metric_rows),
    )


def load_corpus(seed_dir: Path | None = None) -> Corpus:
    """Seed files if present and non-empty, else the built-in demo set."""
    directory = seed_dir or repo_root() / "data" / "seed"
    attempts = _read_json(directory / "attempts.json") if (directory / "attempts.json").is_file() else None
    if isinstance(attempts, dict):
        attempts = attempts.get("attempts")
    if isinstance(attempts, list) and attempts:
        metrics = _read_json(directory / "metrics.json") if (directory / "metrics.json").is_file() else []
        if isinstance(metrics, dict):
            metrics = metrics.get("metrics", [])
        corpus = build_corpus(attempts, metrics if isinstance(metrics, list) else [], "seed")
        if corpus.attempts:
            return corpus
    return build_corpus(BUILTIN_ATTEMPTS, BUILTIN_METRICS, "builtin")
