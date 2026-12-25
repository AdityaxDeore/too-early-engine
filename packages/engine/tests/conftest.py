from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import pytest
from too_early_engine.config import Settings
from too_early_engine.providers import Completion, ProviderError
from too_early_engine.router import ModelRouter, ModelSpec

Reply = str | Exception | Callable[[str, str], str]


class FakeProvider:
    """Scripted provider: replies keyed by agent task name (found in the system prompt)."""

    def __init__(self, name: str = "fake", replies: dict[str, list[Reply]] | None = None, default: Reply | None = None) -> None:
        self.name = name
        self.replies = {k: list(v) for k, v in (replies or {}).items()}
        self.default = default
        self.calls: list[dict[str, Any]] = []

    def _task(self, system: str) -> str:
        for task in self.replies:
            if f"You are the {task} agent" in system or system.split("\n", 1)[0] == task:
                return task
        return ""

    async def complete(self, *, model: str, system: str, prompt: str, max_tokens: int) -> Completion:
        task = self._task(system)
        self.calls.append({"task": task, "model": model, "system": system, "prompt": prompt})
        queue = self.replies.get(task)
        reply = queue.pop(0) if queue else self.default
        if reply is None:
            raise ProviderError(self.name, "no scripted reply")
        if isinstance(reply, Exception):
            raise reply
        text = reply(system, prompt) if callable(reply) else reply
        return Completion(text, tokens_in=len(prompt) // 4, tokens_out=len(text) // 4, model=model, provider=self.name)


def fake_router(*providers: FakeProvider, model: str = "fake-model") -> ModelRouter:
    specs = [ModelSpec(p.name, model) for p in providers]
    chains = {"small": specs, "strong": specs, "critic": list(reversed(specs))}
    return ModelRouter({p.name: p for p in providers}, chains)


def as_json(obj: Any) -> str:
    return json.dumps(obj)


@pytest.fixture
def demo_settings(tmp_path: Any) -> Settings:
    # Empty seed dir forces the built-in demo corpus regardless of data/seed presence.
    return Settings(force_demo=True, seed_dir=tmp_path / "no-seed")
