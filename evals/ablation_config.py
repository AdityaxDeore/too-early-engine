"""The five cumulative cost-ablation configs from SEVEN_PROJECTS_PLAN.md."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AblationConfig:
    name: str
    retrieval_shrink: bool = False
    routing: bool = False
    cache: bool = False
    checks: bool = False


CONFIGS: tuple[AblationConfig, ...] = (
    AblationConfig("1_strong_only"),
    AblationConfig("2_retrieval_shrink", retrieval_shrink=True),
    AblationConfig("3_routing", retrieval_shrink=True, routing=True),
    AblationConfig("4_cache", retrieval_shrink=True, routing=True, cache=True),
    AblationConfig("5_checks", retrieval_shrink=True, routing=True, cache=True, checks=True),
)
