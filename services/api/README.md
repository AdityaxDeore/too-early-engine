# Too Early Engine API

FastAPI service over `packages/engine`. Contract: `docs/CONTRACTS.md`.

## Run locally (demo, zero keys)
```bash
python3.12 -m venv .venv && .venv/bin/pip install -r services/api/requirements-dev.txt
cd services/api
PYTHONPATH=.:../../packages/engine ../../.venv/bin/uvicorn app.main:create_app --factory --port 8000
curl localhost:8000/health
curl -N -X POST localhost:8000/v1/analyze/stream -H 'content-type: application/json' -d '{"idea":"smart glasses"}'
```
Uses `data/seed/*.json` when present, else a tiny built-in demo corpus. SQLite by default.

## Production
`docker compose up --build` from the repo root (Postgres + pgvector, Redis, API). Set
`POSTGRES_PASSWORD` in `.env`. Once any provider key is set the API is live and requires an
API key: put raw keys in `API_KEYS`, or create hashed DB keys with
`PYTHONPATH=.:../../packages/engine python -m app.keys create <name>`.

## Errors
`{"error":{"code","message"}}`: `invalid_input` 422 (411/413 for missing/oversized bodies),
`unauthorized` 401, `budget_exceeded` 402 (daily cap, live mode), `not_found` 404,
`rate_limited` 429 (+ `Retry-After`). `provider_down` (503) is reserved: a provider failing mid-run returns
`status: "partial"` with extractive, sourced output instead of an error.

## Tests
```bash
(cd packages/engine && ../../.venv/bin/python -m pytest -q)
(cd services/api && ../../.venv/bin/python -m pytest -q)
```
