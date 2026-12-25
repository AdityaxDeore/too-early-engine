# Too Early Engine — Improvement Round 1 Plan

> Lead plan (Claude Code, 25 Dec 2026). Executed natively on `feat/improve-r1`,
> one commit per task. Steps use checkbox syntax for tracking.

**Goal:** make the integrated demo correct and impressive end to end (every
blocker status rests on relevant, dated, sourced evidence), verify the real
web + API path in a browser, and leave the repo launch-ready except for
Aditya's keys and accounts.

**Architecture:** the engine is right in shape and wrong in data binding.
Scout matches metrics by blocker *kind* alone, so any `cost` blocker gets any
`cost` metric (solar LCOE for a $1,500 headset) and every status ends up
`unknown`, because no metric has a threshold or history. Fix the binding
(domain gate plus detail terms), give the registry sourced history and
thresholds, then let everything downstream (verdict, wake conditions,
matchmaker, twist, sample data, evals) benefit without new machinery.

**Tech stack:** Python 3.12 (engine, FastAPI, pytest, ruff, mypy --strict),
Next.js 16 + TS strict + vitest (web), MCP python SDK (plugins).

**Spec:** `docs/MASTER_PLAN.md`, `docs/CONTRACTS.md` (frozen v1; additive
errata only, recorded in this plan), `docs/ARCHITECTURE.md`.

## Baseline (measured before any change)

| Suite | Result |
|---|---|
| engine `packages/engine` | 55 passed |
| api `services/api` | 20 passed |
| data + evals | 41 passed |
| plugins (`plugins/`, includes MCP) | 29 passed |
| MCP server alone | 17 passed |
| web vitest | 25 passed; `tsc` clean; `next build` green |

Demo probe, all four homepage examples plus "electric cars" and "video calling":
**every blocker in every run is `unknown`** and every evidence row is
cross-domain (LLM token price used for headset cost, EV sales used for a
privacy backlash, solar LCOE for grocery logistics). "Smart glasses for
navigation" scores `insufficient_evidence 0.25`. Founder Mode with no idea
returns an empty brief: the matchmaker needs a cleared or almost-cleared
blocker, and none exists.

## Muse's list, critiqued

| Item | Call | Reason |
|---|---|---|
| Smart-glasses verdict insufficient, blocker→metric mapping weak | **P0, do it, and it is bigger than reported** | It is not weak, it is wrong for 100% of runs: kind-only matching plus no thresholds or history. Core product promise broken. Task 1–2. |
| Web only verified against mock API | **P0, do it** | Real browser against real uvicorn + `next start`, asserting the live (demo) banner, verdict, SSE trace and alert POST. Task 8. |
| README run instructions are placeholder | **P0, do it** | Cheap, launch-blocking. Task 9. |
| Evals summary path alignment | **P1, do it (small)** | Works today only through the "newest JSON" fallback; name `reports/ablation.json` explicitly. A bigger gap: evals have **never run the real engine**, only a stub. Task 5 adds a temporal-cutoff engine adapter. |
| MCP auth header guess vs API | **Reject as a bug, add proof** | Already aligned: MCP sends `Authorization: Bearer`, and the API accepts Bearer or `X-API-Key` (`services/api/app/security.py:32`). Add a live MCP→API test with auth required, so it stays aligned. Task 6. |
| Founder Mode no-idea empty path | **P1, do it** | Fixed partly by Task 1 (cleared blockers exist). Then make the no-idea run analyse the top matched idea so the brief has attempts, a timeline and a twist. Task 4. |
| Contract error codes drift | **P1, docs + test** | 422 already returns `invalid_input` in contract shape. Drift is three undocumented codes (`unauthorized` 401, `not_found` 404, `internal` 500). Record as additive v1.1 errata in CONTRACTS.md, plus a test that every emitted code is documented. Task 6. |
| Plugins tests not in CI | **P1, do it** | One CI step. Task 7. |
| OpenAI/Gemini price dates stale | **Reject for R1** | Rows are already dated, overridable (`PRICE_TABLE_JSON`) and backed by a conservative ceiling. The pricing pages are JS-rendered and could not be verified here; updating them from memory would invent numbers. README tells the operator to verify before going live. |
| Provider embedder unwired | **Reject for R1** | No keys to test with, so it would be dead, untested code in demo mode. The hash embedder is honest, deterministic and adequate for a 60-row corpus. Wire it in the round that adds keys. |
| pgvector cache unwritten / no Alembic | **Defer to launch round** | No Docker or Postgres in this environment, so neither can be verified. This round changes no schema. Alembic baseline goes in before the first post-launch schema change. |
| PWA no service worker | **Reject** | Install no longer needs a fetch handler, and offline already falls back to labelled sample data. A caching SW risks serving stale analyses in a demo. |
| 3D hover highlight missing | **Reject, already exists** | `apps/web/components/timeline/scene.ts:242` scales the hovered marker 1.25x and switches the cursor. |

## Added by lead

1. **Evidence binding (Task 1).** Metric must share a domain keyword with the attempt; optional `detail_terms` must hit the blocker text. Kind-only matching is gone.
2. **Sourced registry (Task 2).** Every history point and every threshold carries its own `source_url`. Only facts verified against page text this session go in. Unverifiable candidates are listed under Known gaps, not added.
3. **Sample data is real engine output (Task 3).** `apps/web/lib/sample.ts` currently carries hand-written "illustrative" statuses and brief claims (e.g. "Price under $400, the range where standalone headsets started to sell"). That breaks the no-invented-facts rule. Replace it with a generated snapshot of the deterministic demo engine, together with `seedRecord.ts`.
4. **Retrieval precision for short queries (Task 4).** "video calling" pulls IBM Simon and Quibi through single-token coverage. Add a relative score floor.
5. **Real temporal eval (Task 5).** Run the deterministic engine against the 31 cutoff cases. Corpus filtered to attempts before the cutoff; each metric valued at its latest sourced point on or before the cutoff. Publish whatever number comes out.

## Global constraints

- No invented facts, quotes, metrics, thresholds or outcomes. Unsourced → null or dropped.
- Demo mode: offline, zero keys, deterministic. The same input gives the same `AnalysisResult` apart from `run_id` and latency.
- `docs/CONTRACTS.md` shapes unchanged. Only additive errata.
- Type hints, `mypy --strict` clean, ruff clean (CI flags), TS strict, no dead code.
- Web keeps npm (package-lock exists; the pnpm rule is for the portfolio repo).
- Commits on `feat/improve-r1`, no merge to main.

## Review focus

1. A blocker whose kind matches but whose domain does not (a cost blocker on grocery delivery vs an LLM price metric) → `unknown`, evidence `null`. Pinned by a corpus-wide property test in Task 1.
2. An attempt year earlier than every history point → no baseline → `unknown`, never extrapolated. Task 1 test.
3. A threshold present without a `threshold_source_url` in seed data → data test fails. Task 2.
4. Founder Mode with no idea and a profile that matches nothing → valid result with an honest empty brief, no crash. Task 4.
5. Web pointed at a live API that answers 401 (keys required) → an error state, never a silent fall back to sample. Task 8 browser smoke checks the happy path; the existing vitest covers 401.

---

### Task 1: Evidence binding in Scout

**Files:** modify `packages/engine/too_early_engine/corpus.py`, `agents/scout.py`, `demo_data.py`; test `packages/engine/tests/test_scout_binding.py`.

**Interfaces produced:**
- `SeedMetric.detail_terms: tuple[str, ...] = ()` (parsed from `detail_terms`).
- `SeedMetric.history: tuple[tuple[str, float], ...]` unchanged shape (per-point source and label live in the data file and are validated by data tests).
- `match_metric(kind, detail, attempt, metrics) -> SeedMetric | None`, new rule: `kind in metric.kinds` (kinds required), at least one `metric.keywords` phrase equals or is contained in a normalised attempt idea tag (or the reverse), and, if `metric.detail_terms`, at least one term token in the blocker detail. Score = keyword hits ×2 + detail-term hits. Ties are broken by metric order.

- [ ] Write tests: `test_kind_only_metric_never_matches` (metric without keywords → None); `test_cross_domain_cost_rejected` (grocery cost blocker vs LLM price metric → None); `test_domain_match_picks_metric`; `test_detail_terms_required`; `test_seed_corpus_every_match_shares_domain` (all attempts × blockers in the real seed: any match shares a keyword with idea tags); `test_history_before_first_point_is_unknown`.
- [ ] Run → fail. Implement. Add `keywords`/`kinds` to the builtin metric (already has them). Run engine suite → pass.
- [ ] Commit `engine: bind blocker evidence by domain, not kind alone`.

### Task 2: Sourced metric registry and attempts

**Files:** modify `data/seed/metrics.json`, `data/seed/attempts.json`, `data/ingest/schema.py`; test `data/tests/test_seed.py`.

Metric schema v2 (additive): `kinds[]`, `keywords[]` (idea-tag phrases), optional `detail_terms[]`, `higher_is_better`, optional `threshold` + `threshold_source_url` + `threshold_note`, `history[{as_of, value, label, source_url}]`.

Verified this session (page text read):
- Smart-glasses starting price, Ray-Ban Meta, $299, announced 2023-09-27 (about.fb.com). History: Google Glass Explorer $1,500 (Wikipedia; distribution began 2013-04-16), HoloLens Development Edition $3,000 (2016-03-30, Wikipedia), Magic Leap One $2,295 (2018-08-08, Wikipedia citation title).
- BEV battery pack $97/kWh, 2024-12-10, BNEF. BNEF calls $100/kWh a "threshold" → sourced threshold 100, lower is better. Average pack price $115/kWh → same threshold.
- Electric car sales: more than 17 million in 2024 (IEA GEO 2025).
- Share of world population online: 67% (2023), history 16% (2005) and 30% (2010) (ITU via Wikipedia "Global Internet usage").
- Existing energy and LLM-price metrics get domain keywords (solar/energy; large language models + `detail_terms` token/inference/api), so they stop matching unrelated blockers.
- Attempt added: Ray-Ban Meta smart glasses (2023, product, outcome `unknown`, no blockers), Meta newsroom source.

- [ ] Write data tests: `test_metrics_have_domain_keywords_and_kinds`, `test_history_points_sourced`, `test_threshold_requires_source`. Run → fail.
- [ ] Update `schema.py` validators and the seed files. Run data + engine suites → pass. Re-run the probe and record before/after in the commit body.
- [ ] Commit `data: domain-keyed metric registry with sourced history and thresholds`.

### Task 3: Web sample = real engine snapshot

**Files:** create `scripts/export_web_fixtures.py`; generated `apps/web/lib/sample.generated.json` and regenerated `apps/web/lib/seedRecord.ts`; modify `apps/web/lib/sample.ts`; test `apps/web/lib/lib.test.ts` and `packages/engine/tests/test_fixtures_fresh.py`.

- `export_web_fixtures.py [--check]` runs the demo engine for `SAMPLE_IDEA` in verdict and founder mode, with a fixed `run_id` and latency zeroed, and writes the JSON plus `seedRecord.ts`. `--check` exits 1 when the files are stale. The engine test calls `--check`, so data changes force regeneration.
- `sample.ts` keeps its API (`getSample(mode)`, `SAMPLE_IDEA`) and loads the JSON. The UI already labels it as sample.
- [ ] Test: vitest `sample matches contract and has sourced evidence`; pytest `test_web_fixtures_are_fresh`. Implement. Run both. Commit `web: sample data is a recorded demo-engine run, not hand-written`.

### Task 4: Retrieval precision and Founder no-idea path

**Files:** modify `rag.py`, `agents/historian.py`, `agents/base.py`, `agents/judge.py`, `pipeline.py`; test `tests/test_rag.py`, `tests/test_agents.py`.

- `HybridRetriever.search(..., rel_floor: float = 0.45)`: drop hits whose rerank score is below `rel_floor × top score`.
- `RunContext.subject: str` = idea, or in founder mode with no idea, the top matched seed's first idea tag. The DAG makes `retrieve` depend on `matchmaker` (deterministic, ~0 ms). `extractive_summary` with no idea: "No idea given; analysed the closest match to your profile, '<subject>' (from <name> (<year>))." followed by the usual counts.
- [ ] Tests: `test_short_query_drops_weak_tail` ("video calling" returns no IBM Simon); `test_founder_no_idea_analyses_top_match` (attempts non-empty, brief has matched ideas); `test_founder_no_idea_no_match_is_honest` (profile with no overlap → valid result, no crash). Implement, run, commit.

### Task 5: Evals measure the real engine

**Files:** create `evals/engine_adapter.py`; modify `evals/runner.py` (`--engine`, `--out`), `services/api/app/evals.py`; tests `evals/tests/test_engine_adapter.py`, `services/api/tests/test_api.py`.

- `engine_analyze(idea: str, cutoff_year: int) -> dict` builds a `Corpus` with attempts where `year < cutoff_year`, and metrics re-valued at their latest history point ≤ cutoff (dropped if none). Runs the demo engine (keys removed from settings) and returns `model_dump()`.
- `python -m evals.runner --engine --out evals/reports` writes `engine_temporal.json` and `.md`.
- API `latest_summary` prefers `reports/ablation.json` and adds `engine_temporal` when present (additive key).
- [ ] Tests: `test_cutoff_hides_future_attempts_and_metrics`; `test_engine_eval_runs_offline`; API `test_evals_summary_includes_engine_temporal`. Implement, run, commit with measured accuracy in the body.

### Task 6: Contract errata and a live MCP→API test

**Files:** modify `docs/CONTRACTS.md` (append "v1.1 additive errata"); create `services/api/tests/test_live_mcp.py`.

- Errata: error codes also include `unauthorized` (401), `not_found` (404), `internal` (500); validation errors are `invalid_input` at HTTP 422; `/v1/evals/summary` may add `source` and `engine_temporal` keys.
- Live test: start uvicorn on a free port in a thread with `REQUIRE_API_KEY` and one env key. The MCP `ApiClient` with the key gets a full result; without it, a clear unauthorized error. Test `test_every_error_code_documented` greps CONTRACTS for every key in `errors.STATUS`.
- [ ] Write tests, run, commit.

### Task 7: CI covers every suite

**Files:** modify `.github/workflows/ci.yml`: install `mcp` and run `pytest plugins`; run `python -m evals.runner --engine` as a smoke; web job adds `npm test` and `npm run typecheck`. Commit.

### Task 8: Real API + web smoke in a browser

**Files:** create `scripts/smoke_e2e.py` (Playwright via a scratch venv, cached headless Chromium; not a project dependency).

- Boot uvicorn (demo, SQLite temp) and `next start` with `NEXT_PUBLIC_API_URL` at it. In the browser: submit the smart-glasses example; assert the source banner says demo (not sample), the verdict renders, the trace has the engine's steps, and at least one blocker shows a non-unknown status with an evidence link. Submit an alert and assert the API stored it. Repeat with Founder Mode, no idea. Screenshot at desktop and 390 px.
- [ ] Run, fix any defects found, commit.

### Task 9: README and launch checklist

**Files:** modify `README.md`: real verified commands (venv, API, web, tests, evals, MCP), env table pointing to `.env.example`, honest accuracy section with the Task 5 numbers, and a launch checklist that lists only what needs Aditya's accounts or keys. Commit.

## Self-review

- Coverage: every P0/P1 above maps to a task; the rejections carry reasons.
- Interfaces: `match_metric` signature unchanged (Matchmaker reuses it); `RunContext.subject` is used by historian retrieve and judge summary only.
- Proportion: data facts are listed once, in Task 2; no code transcripts.

## Known gaps (filled in at the end of the round)

See the final section appended after execution.
