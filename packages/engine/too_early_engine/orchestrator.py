"""Minimal async DAG runner: parallel independent steps, conditional steps, traces."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from typing import Generic, TypeVar

from .meter import RunMeter
from .models import TraceStep

log = logging.getLogger(__name__)
C = TypeVar("C")


@dataclass(frozen=True)
class StepOutcome:
    detail: str
    status: str = "ok"


@dataclass(frozen=True)
class Step(Generic[C]):
    name: str
    fn: Callable[[C], Awaitable[StepOutcome]]
    deps: tuple[str, ...] = ()
    when: Callable[[C], bool] | None = None
    required: bool = True  # if False, a failure does not skip dependants


OnStep = Callable[[TraceStep], Awaitable[None]]


class CycleError(ValueError):
    pass


class DAG(Generic[C]):
    def __init__(self, steps: Sequence[Step[C]]) -> None:
        names = [s.name for s in steps]
        if len(set(names)) != len(names):
            raise ValueError("duplicate step names")
        for step in steps:
            missing = set(step.deps) - set(names)
            if missing:
                raise ValueError(f"{step.name} depends on unknown steps {sorted(missing)}")
        self.steps = list(steps)
        self.levels = self._levels()

    def _levels(self) -> list[list[Step[C]]]:
        done: set[str] = set()
        remaining = list(self.steps)
        levels: list[list[Step[C]]] = []
        while remaining:
            ready = [s for s in remaining if set(s.deps) <= done]
            if not ready:
                raise CycleError(f"cycle among {[s.name for s in remaining]}")
            levels.append(ready)
            done |= {s.name for s in ready}
            remaining = [s for s in remaining if s.name not in done]
        return levels

    async def run(self, ctx: C, meter: RunMeter, on_step: OnStep | None = None) -> list[TraceStep]:
        status: dict[str, str] = {}
        trace: list[TraceStep] = []
        by_name = {s.name: s for s in self.steps}

        async def run_one(step: Step[C]) -> TraceStep:
            started = time.perf_counter()
            blocked = [d for d in step.deps if status.get(d) == "failed" and by_name[d].required]
            if blocked:
                outcome = StepOutcome(f"skipped: dependency failed ({', '.join(blocked)})", "skipped")
            elif step.when is not None and not step.when(ctx):
                outcome = StepOutcome("skipped: condition not met", "skipped")
            else:
                try:
                    outcome = await step.fn(ctx)
                except Exception as exc:  # noqa: BLE001 - a step failure must not kill the run
                    log.exception("step %s failed", step.name)
                    outcome = StepOutcome(f"failed: {type(exc).__name__}", "failed")
            tokens, cost = meter.for_task(step.name)
            entry = TraceStep(
                step=step.name,
                status=outcome.status,  # type: ignore[arg-type]
                detail=outcome.detail,
                tokens=tokens,
                cost_usd=round(cost, 6),
                latency_ms=int((time.perf_counter() - started) * 1000),
            )
            status[step.name] = entry.status
            if on_step is not None:
                await on_step(entry)
            return entry

        for level in self.levels:
            trace.extend(await asyncio.gather(*(run_one(s) for s in level)))
        return trace
