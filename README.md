# Too Early Engine

[![M8ven Score](https://m8ven.ai/badge/mcp/adityaxdeore/too-early-engine)](https://m8ven.ai/mcp/adityaxdeore/too-early-engine?s=readme)

Ideas fail because they arrive before their blockers clear. This engine
finds who tried your idea before, why it failed (with sources), whether
that reason still holds today, and the measurable conditions that would
wake it up. Founder Mode turns cleared blockers into a startup brief.

First of seven AI projects sharing one engine: hybrid RAG, multi-model
routing with hard budgets, agent orchestration, citation enforcement, and
a live cost panel on every answer. See `docs/MASTER_PLAN.md`.

## Run the demo (zero keys, offline)
Demo mode needs no provider keys and no Docker: with no keys set, the API
runs deterministically on a built-in corpus (`data/seed/*.json`) and SQLite.
Python 3.12 and Node 22 are what CI uses.

API, from the repo root:
```bash
python3 -m venv .venv && .venv/bin/pip install -r services/api/requirements-dev.txt
cd services/api
PYTHONPATH=.:../../packages/engine ../../.venv/bin/uvicorn app.main:create_app --factory --port 8000
```
```bash
curl localhost:8000/health   # {"status":"ok","demo":true,...}
curl -N -X POST localhost:8000/v1/analyze/stream -H 'content-type: application/json' -d '{"idea":"smart glasses"}'
```

Web, in a second terminal from the repo root (API on `:8000`):
```bash
npm ci --prefix apps/web
npm run dev --prefix apps/web   # http://localhost:3000
```
The web app reads `NEXT_PUBLIC_API_URL` (default `http://localhost:8000`).
Copy `.env.example` to `.env` to see every optional setting.

## Docker compose
PostgreSQL + pgvector, Redis and the API (`:8000`):
```bash
cp .env.example .env   # set POSTGRES_PASSWORD (required, letters and digits only); provider keys optional
docker compose up --build
docker compose --profile web up   # also serves apps/web on :3000
```
A one-shot `migrate` service runs `alembic upgrade head` before the API starts,
so the schema (pgvector extension included) comes from migrations. Postgres is
published on `127.0.0.1:5432` only (`POSTGRES_PORT` to change). Check it:
```bash
curl localhost:8000/health   # {"status":"ok","demo":true,"db":"postgres"}
```
Once any provider key is set the API runs live and requires an API key; see
`services/api/README.md`. Compose itself was not run in the environment this
was written in (no Docker); `tests/test_deploy_files.py` guards the wiring and
CI validates the file with `docker compose config`.

## Database migrations
Offline demo: SQLite, and `Store.init()` runs `create_all`, so no migration
step is needed. Against Postgres use Alembic (`packages/engine/migrations`,
URL from `DATABASE_URL`). Compose does this for you. From the host, with
compose's Postgres up:
```bash
cd packages/engine
DATABASE_URL=postgresql://tee:$POSTGRES_PASSWORD@127.0.0.1:5432/too_early ../../.venv/bin/alembic upgrade head
../../.venv/bin/alembic revision --autogenerate -m "describe change"   # after editing store.py models
```
Do not start the API on an empty Postgres before migrating: its `create_all`
would create tables Alembic then refuses to recreate. If that happened, run
`alembic stamp head` once. `tests/test_migrations.py` fails if the migrations
drift from the models.

## Architecture
One engine, three front doors: the Next.js web app (`apps/web`), the MCP
server (`plugins/mcp-server`) and the public API (`services/api`, FastAPI).
All return the same `AnalysisResult`. The engine (`packages/engine`) runs an
agent DAG (Historian, Coroner, Scout, Critic, Judge, plus Founder agents)
over hybrid retrieval, a model router with budgets, caching and
citation/quote checks. Seed data and ingestion live in `data/`. Parts of the
design are still a target, not built; `docs/ARCHITECTURE.md` marks which.

## MCP server and Claude plugin
`plugins/mcp-server` is a stdio MCP proxy to the API with four tools
(`analyze_idea`, `founder_brief`, `check_wake_conditions`, `trend_metrics`).
With the API running:
```bash
./plugins/mcp-server/install.sh
```
`plugins/claude-skill/SKILL.md` is the matching skill and
`plugins/.claude-plugin/plugin.json` the plugin manifest. Details:
`plugins/mcp-server/README.md`.

## Evals
`evals/` holds 31 temporal-cutoff cases (same idea at an early and a late
cutoff year, with sourced later history) and a cost ablation harness.
```bash
export PYTHONPATH=packages/engine:services/api
python -m evals.runner --engine --out evals/reports   # real engine, offline
python -m evals.ablation --stub                       # harness check only
```
Run from the repo root with the API requirements installed (see above).
Stub numbers say nothing about the engine. Method and honesty rules:
`evals/README.md`.

## Tests
```bash
(cd packages/engine && ../../.venv/bin/python -m pytest -q)
(cd services/api && ../../.venv/bin/python -m pytest -q)
npm run typecheck --prefix apps/web && npm test --prefix apps/web
```
CI (`.github/workflows/ci.yml`) also runs the plugins tests, the offline
engine eval and a browser end-to-end smoke (`scripts/smoke_e2e.py`).

## Status and gaps
- The zero-key demo is the path documented and checked here. Live provider
  mode needs your own keys and is not covered by the offline smoke tests.
- The seed corpus is small. Anything the data cannot source shows as
  `unknown` rather than being guessed.
- No accuracy or cost-savings numbers are published. Reports are
  generated by the harness and are not committed.
- Projects 2 to 7 are specs only: `docs/SEVEN_PROJECTS_PLAN.md`,
  `docs/ROADMAP_2_TO_7.md`.

## Docs
[Master plan](docs/MASTER_PLAN.md) ·
[Contracts](docs/CONTRACTS.md) ·
[Architecture](docs/ARCHITECTURE.md) ·
[Security](docs/SECURITY.md) ·
[Improvement round 1](docs/IMPROVE_R1_PLAN.md) ·
[Seven projects](docs/SEVEN_PROJECTS_PLAN.md) ·
[Roadmap 2 to 7](docs/ROADMAP_2_TO_7.md) ·
[Lane notes](docs/lanes)
