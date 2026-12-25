You are the ENGINE lane (Claude Opus, heavy) for Too Early Engine.
Read CLAUDE.md, docs/MASTER_PLAN.md, docs/CONTRACTS.md, docs/SEVEN_PROJECTS_PLAN.md.
Brainstorm briefly in your head, then BUILD. Ownership ONLY: services/api,
packages/engine, infra, docker-compose.yml, .github/workflows/ci.yml.
Do not touch apps/, data/, evals/, plugins/ (seed data may not exist yet:
code must load data/seed/*.json if present, else use a tiny built-in demo
set inside packages/engine so tests pass standalone).

Build a production-grade shared AI engine + FastAPI service:
1. packages/engine (pure python, typed, pydantic models matching CONTRACTS):
   - models.py: AnalysisResult etc exactly per contract.
   - rag.py: hybrid retrieval over seed attempts/docs: lexical TF-IDF/BM25
     implemented in stdlib + deterministic hash-embedding vector search,
     RRF fusion, rerank heuristic, context shrinker with token budget,
     chunking. Provider-embedding interface for when keys exist.
   - router.py: multi-model router. Providers via httpx: Anthropic,
     OpenAI-compatible (OpenAI/NVIDIA/Ollama), Gemini. Tiers small/strong/
     critic (critic must pick a different provider than strong when possible).
     Difficulty routing, fallback chain on provider failure, hard per-request
     budget, token+cost accounting with a price table (mark prices as
     config, dated), exact cache + semantic cache (embedding similarity),
     structured JSON output validation with one capped repair retry.
     No keys => DemoProvider: deterministic extractive answers from
     retrieved sources, clearly labelled demo, zero cost. Never fake facts.
   - agents.py: DAG orchestrator (parallel independent steps, per-agent
     token budget, shared structured blocker ledger, debate/Critic only on
     disagreement or low confidence): Historian, Coroner (quote or unknown),
     Scout (dated metric evidence), Critic, Judge (adds no new facts),
     Founder agents (Matchmaker, CompetitorAnalyst, Innovator,
     ExperimentCoach). Citation enforcement: drop unsourced claims, verify
     quotes are substrings of source text when text available.
   - safety.py: prompt-injection defence (retrieved text delimited as data,
     strip instruction-like lines), PII masking, SSRF guard (block private
     IPs/localhost, scheme allowlist), input limits.
   - store.py: SQLAlchemy models (users, api_keys hashed, ideas, attempts,
     blockers, metrics, wake_conditions, verdicts/runs, alerts, cost_ledger,
     cache_entries); SQLite default, Postgres via DATABASE_URL; pgvector
     column used when on Postgres (guarded so SQLite tests pass).
2. services/api: FastAPI app implementing every endpoint in CONTRACTS
   incl SSE stream, API-key auth (optional in demo), rate limiting,
   security headers, CORS allowlist, structured errors, /health.
   requirements.txt pinned reasonably; python 3.12 venv for tests.
3. infra/docker-compose.yml at repo root docker-compose.yml: postgres
   pgvector + redis + api (+web placeholder profile). CI workflow:
   python tests + (web build only if apps/web/package.json exists).
4. Tests (pytest): retrieval fusion, router budget/fallback/cache, agent
   pipeline on demo data end-to-end, citation dropping, injection defence,
   API endpoints incl SSE + errors. Run them; all green or report honestly.
Commit on branch feat/engine-core. Final report per CLAUDE.md.
Use skills: systematic-debugging, verification-before-completion if helpful.
Activate best relevant installed skills; do not waste tokens on UI skills.
