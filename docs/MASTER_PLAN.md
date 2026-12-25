# Too Early Engine — master plan (25 Dec 2026)

Flagship first of the seven projects in `SEVEN_PROJECTS_PLAN.md`. Brutal rule:
seven half-built projects lose to one finished, measured, usable one. So all
parallel lanes build **Project 1 + the shared engine** the other six reuse.
Projects 2–7 get specs/roadmap only until Project 1 passes its gates.

## Product
Type any idea → sourced timeline of earlier attempts → why each failed
(blocker ledger with exact quotes) → is each blocker cleared today (dated
metric + source) → verdict + strongest counterargument → wake-up conditions
+ alerts. Founder Mode: no-idea matchmaking, competitor weaknesses,
evidence-tied improvements, one twist from a newly cleared blocker, first
cheap experiment, one-page brief export.

## Architecture (shared engine, reused by projects 2–7)
- `apps/web` — Next.js + TypeScript, interactive 3D timeline (three.js),
  GSAP motion, PWA, answer-first, live cost panel, founder mode.
- `services/api` — FastAPI. Auth (hashed API keys), rate limits, budgets,
  SSE progress, structured logs, traces with tokens/cost/latency per step.
- `packages/engine` — agent DAG orchestration (Historian, Coroner, Scout,
  Critic, Judge + Founder agents), hybrid RAG (lexical + vector, RRF fusion,
  rerank), model router (small → strong escalation, critic on a different
  provider, fallback chain), exact+semantic cache, context compression,
  per-agent token budgets, citation/quote enforcement, prompt-injection
  defence for retrieved text, PII masking.
- DB — PostgreSQL + pgvector in production (docker-compose), SQLite for
  zero-key local/demo/tests. Redis for cache/queue when present, in-process
  fallback. Alembic-style migrations kept portable.
- `data/` — seed corpus of real attempts (source URL per row, quotes only
  when verbatim-verifiable, else `quote: null`), OpenAlex + USPTO
  PatentsView ingestion clients, trend-metric registry.
- `evals/` — temporal-cutoff accuracy set, 5-config cost ablation
  (accuracy/cost/tokens/latency), recognition-contamination flag.
- `plugins/` — MCP server + Claude skill/plugin so the same engine answers
  inside Claude Code.

## Cost discipline (the demo)
Cheapest step first: cache → retrieval shrink → small model → checks →
strong model only on failure/disagreement. Every answer shows models run,
tokens, USD cost, USD saved vs strong-only, cache hits. Per-request budget
hard cap; BYOK supported; demo mode runs fully offline on seed data with
deterministic extractive answers (labelled demo, never fake AI claims).

## Security
Secrets only via env. API keys hashed at rest. SSRF guard on fetchers,
allowlisted source domains for ingestion, retrieved text treated as data
never instructions, output schema validation, input size limits, CORS
allowlist, security headers, no face recognition, no invented quotes,
claim without source is dropped automatically.

## Gates (stage passes only when checked)
1. Thin slice: idea → sourced verdict offline on seed data, tests green.
2. Real data: OpenAlex live (key optional), patents client ready for key.
3. Founder Mode + Critic + wake conditions + alerts.
4. Web: build green, sloplint clean, visual check desktop+mobile.
5. MCP/skill returns same answer shape as API.
6. Launch: hosting + public accuracy page (needs Aditya's accounts/keys).

## Lane ownership (parallel Claude Opus, isolated worktrees)
- `feat/engine-core` → `services/api`, `packages/engine`, `infra`, root compose
- `feat/web-3d` → `apps/web`
- `feat/data-evals` → `data`, `evals`
- `feat/mcp-founder` → `plugins`, `docs/ROADMAP_2_TO_7.md`, `docs/SECURITY.md`
Shared contract: `docs/CONTRACTS.md` — frozen; changes need lead approval.
Integration to `main` by lead only, after tests.
