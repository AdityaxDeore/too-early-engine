# Frozen contracts v1

## POST /v1/analyze
Request:
```json
{"idea":"smart glasses for navigation","mode":"verdict|founder",
 "budget_usd":0.50,"founder_profile":{"skills":[],"interests":[],
 "budget":"low|medium|high","time":"weeks|months","location":"Pune"}}
```
Response `AnalysisResult`:
```json
{"run_id":"uuid","status":"complete|partial","demo":true,
 "idea":"...","mode":"verdict",
 "verdict":{"label":"now|almost|too_early|already_exists|insufficient_evidence",
   "confidence":0.0,"summary":"...","counterargument":"..."},
 "attempts":[{"name":"Google Glass","year":2013,"type":"startup|patent|paper|product",
   "outcome":"failed|discontinued|succeeded|unknown","summary":"...",
   "source_url":"https://...","source_title":"..."}],
 "blockers":[{"kind":"battery|cost|compute|law|demand|distribution|tech|other",
   "detail":"...","quote":"verbatim or null","attempt_name":"...",
   "status":"cleared|almost|still_blocked|unknown",
   "evidence":{"metric":"...","value":"...","as_of":"2026-01-01",
     "source_url":"https://..."}}],
 "wake_conditions":[{"metric":"...","threshold":"...","current":"...",
   "status":"met|near|unmet|unknown","source_url":"https://..."}],
 "competitors":[{"name":"...","status":"live|dead|close","weakness":"...",
   "source_url":"https://..."}],
 "founder_brief":{"matched_ideas":[],"improvements":[],"twist":"...",
   "first_experiment":{"test":"...","audience":"...","kill_criterion":"..."}} ,
 "cost_panel":{"models":[{"name":"demo-extractive","tier":"small|strong|critic",
   "tokens_in":0,"tokens_out":0,"cost_usd":0.0}],
   "total_cost_usd":0.0,"saved_usd":0.0,"cache_hits":0,"latency_ms":0},
 "trace":[{"step":"historian","status":"ok|skipped|failed","detail":"...",
   "tokens":0,"cost_usd":0.0,"latency_ms":0}]}
```
`founder_brief` null in verdict mode. Every attempt/blocker evidence needs
`source_url`; unsourced claims are dropped, never invented.

## Other endpoints
- `GET /health` → `{"status":"ok","demo":bool,"db":"sqlite|postgres"}`
- `GET /v1/runs/{run_id}` → stored AnalysisResult
- `POST /v1/analyze/stream` → SSE `event: step` per trace step, final
  `event: result` with AnalysisResult JSON.
- `GET /v1/metrics/trends` → `{"metrics":[{metric,value,unit,as_of,source_url}]}`
- `POST /v1/alerts` `{email,idea,wake_condition}` → `{"id":"...","status":"watching"}`
  (email validated, stored hashed-domain-minimal; no mail sent in demo)
- `GET /v1/evals/summary` → latest ablation table or `{"status":"not_run"}`

## Errors
`{"error":{"code":"budget_exceeded|rate_limited|invalid_input|provider_down",
"message":"..."}}` with matching HTTP status. Partial results preferred
over hard failure when a provider dies mid-run.

## Seed data format (`data/seed/attempts.json`)
Array of attempts with `idea_tags[]`, `blockers[]` (kind/detail/quote|null),
`source_url`, `source_title`. Trend metrics in `data/seed/metrics.json`.
Engine must run on seed alone with zero keys.

## v1.1 additive errata (lead, 25 Dec 2026)
No shape in v1 changes. These record what the integrated build does and
clients must already handle:
- Error codes beyond the four above, same body shape: `unauthorized` 401
  (missing or invalid API key when keys are required), `not_found` 404
  (unknown run id or route), `internal` 500. Contract codes map to
  `invalid_input` 422 (request-body validation errors included),
  `budget_exceeded` 402, `rate_limited` 429, `provider_down` 503.
- `blockers[].evidence` is `null` when no dated, sourced metric in the
  registry speaks to that blocker; its `status` is then `unknown`.
- Founder mode with an empty `idea` and a `founder_profile`: the engine
  analyses the closest matched old idea; `idea` in the result stays `""`
  and `verdict.summary` names the match.
- `GET /v1/evals/summary` with `status: "ok"` also returns `source` (report
  path) and, when present, `engine_temporal` (the real-engine temporal
  cutoff eval report).
