"""FastAPI service exposing the shared engine (contract: docs/CONTRACTS.md v1)."""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from too_early_engine import AnalysisResult, AnalyzeRequest, Engine, Settings
from too_early_engine.cache import make_kv
from too_early_engine.config import repo_root
from too_early_engine.models import TraceStep
from too_early_engine.safety import InputRejected, mask_pii
from too_early_engine.semantic_store import SemanticStore
from too_early_engine.store import Store

from . import errors
from .errors import ApiError, error_body
from .evals import latest_summary
from .security import KeyChecker, RateLimiter, guard_middleware, identity, presented_key

log = logging.getLogger("too_early.api")


class AlertRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr
    idea: str = Field(min_length=3, max_length=500)
    wake_condition: str = Field(min_length=3, max_length=300)


class Services:
    def __init__(self, settings: Settings, engine: Engine, store: Store) -> None:
        self.settings, self.engine, self.store = settings, engine, store
        self.keys = KeyChecker(settings.api_keys, store)
        self.limiter = RateLimiter(make_kv(settings.redis_url), settings.rate_limit_per_min)

    @property
    def auth_required(self) -> bool:
        # Live providers cost money, so keys are mandatory once any provider key is set.
        return self.settings.require_api_key or not self.engine.demo


def create_app(settings: Settings | None = None, engine: Engine | None = None, store: Store | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    store = store or Store(settings.database_url)
    # Exact LLM cache: Redis when configured, else persisted in the DB's cache_entries table.
    engine = engine or Engine(
        settings,
        kv=make_kv(settings.redis_url) if settings.redis_url else store,
        semantic_backend=SemanticStore(store),
    )
    services = Services(settings, engine, store)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        store.init()
        store.sync_metrics(engine.corpus.metrics)
        if services.auth_required and not settings.api_keys:
            log.warning("API keys required but API_KEYS is empty: create one with `python -m app.keys create <name>`")
        yield

    app = FastAPI(title="Too Early Engine API", version="1.0.0", lifespan=lifespan)
    app.state.services = services
    errors.install(app)
    app.middleware("http")(guard_middleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "Authorization", "X-API-Key"],
        max_age=600,
    )

    async def guard(request: Request) -> None:
        if services.auth_required:
            key = presented_key(request)
            if not key or not services.keys.valid(key):
                raise ApiError("unauthorized", "missing or invalid API key")
        services.limiter.hit(identity(request))

    async def prepare(body: AnalyzeRequest) -> AnalyzeRequest:
        if engine.demo:
            return body
        remaining = settings.daily_budget_usd - await asyncio.to_thread(store.spent_today)
        if remaining <= 0:
            raise ApiError("budget_exceeded", f"daily budget of ${settings.daily_budget_usd:.2f} is used up")
        return body.model_copy(update={"budget_usd": min(body.budget_usd, remaining)})

    async def run_analysis(body: AnalyzeRequest, on_step: Any = None) -> AnalysisResult:
        try:
            result = await engine.analyze(await prepare(body), on_step=on_step)
        except InputRejected as exc:
            raise ApiError("invalid_input", str(exc)) from exc
        await asyncio.to_thread(store.save_run, result)
        return result

    @app.get("/health")
    async def health() -> JSONResponse:
        ok = await asyncio.to_thread(store.ping)
        body = {"status": "ok" if ok else "degraded", "demo": engine.demo, "db": store.dialect}
        return JSONResponse(body, status_code=200 if ok else 503)

    @app.post("/v1/analyze", dependencies=[Depends(guard)])
    async def analyze(body: AnalyzeRequest) -> AnalysisResult:
        return await run_analysis(body)

    @app.post("/v1/analyze/stream", dependencies=[Depends(guard)])
    async def analyze_stream(body: AnalyzeRequest) -> StreamingResponse:
        prepared = await prepare(body)  # budget errors surface as a normal JSON error before streaming
        queue: asyncio.Queue[tuple[str, str] | None] = asyncio.Queue()

        async def on_step(step: TraceStep) -> None:
            await queue.put(("step", step.model_dump_json()))

        async def runner() -> None:
            try:
                result = await run_analysis(prepared, on_step)
                await queue.put(("result", result.model_dump_json()))
            except ApiError as exc:
                await queue.put(("error", json.dumps(error_body(exc.code, exc.message))))
            except Exception:  # noqa: BLE001 - report as an SSE error event, never a dropped stream
                log.exception("stream run failed")
                await queue.put(("error", json.dumps(error_body("internal", "unexpected server error"))))
            finally:
                await queue.put(None)

        async def events() -> AsyncIterator[str]:
            task = asyncio.create_task(runner())
            try:
                while (item := await queue.get()) is not None:
                    yield f"event: {item[0]}\ndata: {item[1]}\n\n"
            finally:
                if not task.done():
                    task.cancel()

        return StreamingResponse(
            events(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    @app.get("/v1/runs/{run_id}", dependencies=[Depends(guard)])
    async def get_run(run_id: str) -> AnalysisResult:
        result = await asyncio.to_thread(store.get_run, run_id[:64])
        if result is None:
            raise ApiError("not_found", "run not found")
        return result

    @app.get("/v1/metrics/trends", dependencies=[Depends(guard)])
    async def trends() -> dict[str, list[dict[str, Any]]]:
        return {"metrics": await asyncio.to_thread(store.list_metrics)}

    @app.post("/v1/alerts", dependencies=[Depends(guard)], status_code=201)
    async def create_alert(body: AlertRequest) -> dict[str, str]:
        alert_id = await asyncio.to_thread(
            store.add_alert, str(body.email), mask_pii(body.idea), mask_pii(body.wake_condition)
        )
        return {"id": alert_id, "status": "watching"}

    @app.get("/v1/evals/summary", dependencies=[Depends(guard)])
    async def evals_summary() -> dict[str, Any]:
        return latest_summary(settings.evals_dir or repo_root() / "evals")

    return app
