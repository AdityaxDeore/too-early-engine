"""Pydantic models matching docs/CONTRACTS.md (frozen v1)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Mode = Literal["verdict", "founder"]
VerdictLabel = Literal["now", "almost", "too_early", "already_exists", "insufficient_evidence"]
AttemptType = Literal["startup", "patent", "paper", "product"]
Outcome = Literal["failed", "discontinued", "succeeded", "unknown"]
BlockerKind = Literal["battery", "cost", "compute", "law", "demand", "distribution", "tech", "other"]
BlockerStatus = Literal["cleared", "almost", "still_blocked", "unknown"]
WakeStatus = Literal["met", "near", "unmet", "unknown"]
CompetitorStatus = Literal["live", "dead", "close"]
Tier = Literal["small", "strong", "critic"]
StepStatus = Literal["ok", "skipped", "failed"]

BLOCKER_KINDS: tuple[str, ...] = BlockerKind.__args__  # type: ignore[attr-defined]
ATTEMPT_TYPES: tuple[str, ...] = AttemptType.__args__  # type: ignore[attr-defined]
OUTCOMES: tuple[str, ...] = Outcome.__args__  # type: ignore[attr-defined]

MAX_IDEA_CHARS = 500
MAX_PROFILE_ITEM_CHARS = 60


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ---- request -------------------------------------------------------------


class FounderProfile(_Strict):
    skills: list[str] = Field(default_factory=list, max_length=20)
    interests: list[str] = Field(default_factory=list, max_length=20)
    budget: Literal["low", "medium", "high"] | None = None
    time: Literal["weeks", "months"] | None = None
    location: str | None = Field(default=None, max_length=MAX_PROFILE_ITEM_CHARS)

    @field_validator("skills", "interests")
    @classmethod
    def _short_items(cls, items: list[str]) -> list[str]:
        cleaned = [i.strip() for i in items if i and i.strip()]
        if any(len(i) > MAX_PROFILE_ITEM_CHARS for i in cleaned):
            raise ValueError(f"each item must be <= {MAX_PROFILE_ITEM_CHARS} chars")
        return cleaned


class AnalyzeRequest(_Strict):
    idea: str = Field(default="", max_length=MAX_IDEA_CHARS)
    mode: Mode = "verdict"
    budget_usd: float = Field(default=0.50, ge=0.0, le=5.0)
    founder_profile: FounderProfile | None = None

    @model_validator(mode="after")
    def _idea_required_for_verdict(self) -> AnalyzeRequest:
        if self.mode == "verdict" and len(self.idea.strip()) < 3:
            raise ValueError("idea must be at least 3 characters in verdict mode")
        if self.mode == "founder" and not self.idea.strip() and self.founder_profile is None:
            raise ValueError("founder mode needs an idea or a founder_profile")
        return self


# ---- response ------------------------------------------------------------


class Verdict(_Strict):
    label: VerdictLabel
    confidence: float = Field(ge=0.0, le=1.0)
    summary: str
    counterargument: str


class Attempt(_Strict):
    name: str
    year: int | None
    type: AttemptType
    outcome: Outcome
    summary: str
    source_url: str
    source_title: str


class Evidence(_Strict):
    metric: str
    value: str
    as_of: str
    source_url: str


class Blocker(_Strict):
    kind: BlockerKind
    detail: str
    quote: str | None
    attempt_name: str
    status: BlockerStatus = "unknown"
    evidence: Evidence | None = None


class WakeCondition(_Strict):
    metric: str
    threshold: str
    current: str
    status: WakeStatus
    source_url: str


class Competitor(_Strict):
    name: str
    status: CompetitorStatus
    weakness: str
    source_url: str


class FirstExperiment(_Strict):
    test: str
    audience: str
    kill_criterion: str


class FounderBrief(_Strict):
    matched_ideas: list[str] = Field(default_factory=list)
    improvements: list[str] = Field(default_factory=list)
    twist: str | None = None
    first_experiment: FirstExperiment | None = None


class ModelUsage(_Strict):
    name: str
    tier: Tier
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0


class CostPanel(_Strict):
    models: list[ModelUsage] = Field(default_factory=list)
    total_cost_usd: float = 0.0
    saved_usd: float = 0.0
    cache_hits: int = 0
    latency_ms: int = 0


class TraceStep(_Strict):
    step: str
    status: StepStatus
    detail: str
    tokens: int = 0
    cost_usd: float = 0.0
    latency_ms: int = 0


class AnalysisResult(_Strict):
    run_id: str
    status: Literal["complete", "partial"]
    demo: bool
    idea: str
    mode: Mode
    verdict: Verdict
    attempts: list[Attempt] = Field(default_factory=list)
    blockers: list[Blocker] = Field(default_factory=list)
    wake_conditions: list[WakeCondition] = Field(default_factory=list)
    competitors: list[Competitor] = Field(default_factory=list)
    founder_brief: FounderBrief | None = None
    cost_panel: CostPanel = Field(default_factory=CostPanel)
    trace: list[TraceStep] = Field(default_factory=list)


class TrendMetric(_Strict):
    metric: str
    value: float | int | str
    unit: str
    as_of: str
    source_url: str
