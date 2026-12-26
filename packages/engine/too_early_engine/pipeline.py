"""Engine: wires corpus, retriever, router and the agent DAG into one analyze() call."""

from __future__ import annotations

import time
import uuid

from .agents.base import RunContext
from .agents.coroner import coroner
from .agents.founder import competitor_analyst, experiment_coach, innovator, matchmaker
from .agents.historian import historian, retrieve
from .agents.judge import critic, judge, needs_critic
from .agents.scout import scout
from .cache import KV, SemanticBackend
from .config import Settings
from .corpus import Corpus, load_corpus
from .embeddings import make_embedder
from .ledger import EvidenceCache
from .meter import RunMeter
from .models import AnalysisResult, AnalyzeRequest, FounderBrief, TrendMetric, Verdict
from .orchestrator import DAG, OnStep, Step
from .rag import HybridRetriever, corpus_documents
from .router import ModelRouter
from .safety import sanitize_idea


def _founder(ctx: RunContext) -> bool:
    return ctx.request.mode == "founder"


def build_dag() -> DAG[RunContext]:
    """Independent steps share a level and run in parallel (e.g. coroner || competitor_analyst)."""
    return DAG(
        [
            Step("matchmaker", matchmaker, when=_founder, required=False),
            # Retrieval waits for the (deterministic, fast) matchmaker so a founder run with no idea
            # can analyse the closest matched idea instead of returning an empty brief.
            Step("retrieve", retrieve, deps=("matchmaker",)),
            Step("historian", historian, deps=("retrieve",)),
            Step("coroner", coroner, deps=("historian",)),
            Step("competitor_analyst", competitor_analyst, deps=("historian",), when=_founder, required=False),
            Step("scout", scout, deps=("coroner",)),
            Step("critic", critic, deps=("scout",), when=needs_critic, required=False),
            Step("innovator", innovator, deps=("scout", "competitor_analyst"), when=_founder, required=False),
            Step("judge", judge, deps=("critic",)),
            Step("experiment_coach", experiment_coach, deps=("innovator", "matchmaker"), when=_founder, required=False),
        ]
    )


class Engine:
    """Shared engine entry point. Safe to reuse across requests (caches are internal)."""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        corpus: Corpus | None = None,
        router: ModelRouter | None = None,
        kv: KV | None = None,
        semantic_backend: SemanticBackend | None = None,
    ) -> None:
        self.settings = settings or Settings.from_env()
        self.corpus = corpus or load_corpus(self.settings.seed_dir)
        self.router = router or ModelRouter.from_settings(self.settings, kv=kv, semantic_backend=semantic_backend)
        self.retriever = HybridRetriever(corpus_documents(self.corpus), make_embedder(self.settings))
        self.evidence_cache = EvidenceCache()
        self.dag = build_dag()

    @property
    def demo(self) -> bool:
        return self.router.demo

    def trends(self) -> list[TrendMetric]:
        return [m.to_trend() for m in self.corpus.metrics]

    async def analyze(
        self, request: AnalyzeRequest, on_step: OnStep | None = None, run_id: str | None = None
    ) -> AnalysisResult:
        started = time.perf_counter()
        idea = sanitize_idea(request.idea)
        budget = min(request.budget_usd, self.settings.max_request_budget_usd)
        meter = RunMeter(budget)
        ctx = RunContext(
            request=request,
            idea=idea,
            subject=idea,
            corpus=self.corpus,
            retriever=self.retriever,
            router=self.router,
            meter=meter,
            evidence_cache=self.evidence_cache,
        )
        trace = await self.dag.run(ctx, meter, on_step)
        label, confidence = ctx.prelim
        failed = any(t.status == "failed" for t in trace)
        brief = None
        if request.mode == "founder":
            brief = FounderBrief(
                matched_ideas=ctx.matched_ideas,
                improvements=ctx.improvements,
                twist=ctx.twist,
                first_experiment=ctx.first_experiment,
            )
        return AnalysisResult(
            run_id=run_id or str(uuid.uuid4()),
            status="partial" if ctx.partial or failed else "complete",
            demo=self.demo,
            idea=idea,
            mode=request.mode,
            verdict=Verdict(
                label=label,  # type: ignore[arg-type]
                confidence=confidence,
                summary=ctx.summary or "Analysis incomplete.",
                counterargument=ctx.counterargument or "Not enough evidence to argue either way.",
            ),
            attempts=ctx.attempts,
            blockers=ctx.ledger.to_blockers(),
            wake_conditions=ctx.wake_conditions,
            competitors=ctx.competitors,
            founder_brief=brief,
            cost_panel=meter.cost_panel(int((time.perf_counter() - started) * 1000)),
            trace=trace,
        )
