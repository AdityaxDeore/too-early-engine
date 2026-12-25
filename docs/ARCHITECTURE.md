# Too Early Engine: architecture

25 Dec 2026 · owner: mcp-founder lane · status: design. Parts marked
*(built)* exist on a branch; the rest is the agreed target for the engine,
API and data lanes. Contract: `docs/CONTRACTS.md` (frozen v1).

This document explains how one question becomes a sourced answer, how
cost stays low, how the engine scales and fails, and why each choice was
made. Sections 11–12 are the decision records, written so each choice
can be defended in an interview.

---

## 1. System context

```mermaid
flowchart LR
  user([Founder / developer])
  claude([Claude Code / MCP client])
  web["apps/web<br/>Next.js PWA"]
  mcp["plugins/mcp-server<br/>stdio MCP proxy (built)"]
  api["services/api<br/>FastAPI"]
  eng["packages/engine<br/>agent DAG + RAG + router"]
  db[("Postgres + pgvector<br/>(SQLite in demo)")]
  redis[("Redis<br/>cache · queue · pubsub")]
  llm["LLM providers<br/>small · strong · critic"]
  src["Sources<br/>OpenAlex · PatentsView · post-mortems"]

  user --> web --> api
  user --> claude --> mcp --> api
  api --> eng
  eng --> db
  eng --> redis
  eng --> llm
  ingest["data/ ingestion jobs"] --> src
  ingest --> db
```

One engine, three front doors (web, MCP, public API). Every door returns the
same `AnalysisResult`, which is MASTER_PLAN gate 5. The MCP server holds
no logic beyond input checks and rendering, so it cannot drift from the API.

## 2. Request lifecycle

```mermaid
sequenceDiagram
  participant C as Client (web / MCP)
  participant A as API
  participant G as Budget guard
  participant K as Cache
  participant E as Engine DAG
  participant M as Model router
  C->>A: POST /v1/analyze {idea, mode, budget_usd}
  A->>A: auth (hashed key) · rate limit · size limits
  A->>G: open budget(run_id, budget_usd)
  A->>K: exact lookup(norm(idea), mode, corpus_v, prompt_v)
  alt hit and sources unchanged
    K-->>A: AnalysisResult (cache_hits+1)
  else miss
    A->>E: run(idea, mode, budget)
    E->>M: per-agent calls (small first)
    M-->>E: structured JSON + tokens + cost
    E-->>A: AnalysisResult (+trace)
    A->>K: store
  end
  A-->>C: JSON, or SSE: event step* then event result
```

Partial results beat hard failures. If a provider dies mid-run, finished
steps are kept, failed steps are marked `failed` in `trace`, and
`status` is `partial`.

## 3. Agent orchestration

```mermaid
flowchart TD
  Q[Idea] --> N[Normalise + tag<br/>no LLM]
  N --> H[Historian<br/>attempts, source required]
  H --> CO[Coroner<br/>blockers, verbatim quote or null]
  CO --> L[(Blocker ledger)]
  L --> S[Scout<br/>dated metric per blocker]
  S --> D{Two judges agree<br/>per blocker?}
  D -- yes --> J[Judge<br/>verdict, no new facts]
  D -- no --> CR[Critic<br/>different provider]
  CR --> J
  J --> W[Wake conditions<br/>from unmet/near blockers]
  J -->|mode=founder| F
  subgraph F[Founder agents]
    MM[Matchmaker] --> CA[Competitor Analyst] --> IN[Innovator<br/>twist must cite a cleared blocker] --> EC[Experiment Coach]
  end
  W --> V[Validator<br/>schema + citation + quote check]
  F --> V
  V --> R[AnalysisResult]
```

**DAG, not chat.** Agents never talk to each other in free text. Each one
reads typed rows from the **blocker ledger** and writes typed rows back:

```text
LedgerFact {attempt_id, kind, detail, quote|null, source_url,
            status, metric_id|null, value, as_of, produced_by, model, prompt_v}
```

This is the main context-economy lever (section 6): an agent's prompt holds
only the ledger rows it needs, never another agent's transcript.

**Rules enforced in code, not prompts:**
- Historian rows without `source_url` are dropped before the ledger.
- A Coroner `quote` must appear verbatim, after whitespace normalisation, in
  the retrieved source text. If it does not, it becomes `null` and the status
  becomes `unknown`.
- Scout `evidence` needs `as_of` and `source_url`, otherwise status is `unknown`.
- Judge output is checked against the ledger. A claim that matches no ledger
  row is removed.
- The Innovator's `twist` must reference a ledger row with `status=cleared`,
  or it is dropped.

**Parallelism.** Scout fans out per blocker. Founder agents run after the
Judge, but Competitor Analyst retrieval can start as soon as Historian
finishes. Early stopping: if the Historian finds nothing above the
relevance floor, the run short-circuits to `insufficient_evidence` without
calling any model.

**Orchestrator choice.** LangGraph (per SEVEN_PROJECTS_PLAN) or a small
in-house DAG runner. Both work because agents are pure functions
`(ledger_slice, budget) -> facts`. See ADR-03.

## 4. RAG layers

```mermaid
flowchart LR
  subgraph Offline[Offline / batch]
    I[Ingest<br/>allowlisted domains] --> CL[Clean + dedupe<br/>content hash]
    CL --> CH[Chunk<br/>section-aware, ~300-500 tokens]
    CH --> EM[Embed<br/>batch API / local model]
    CH --> LX[Lexical index<br/>FTS5 / tsvector]
    EM --> VX[pgvector HNSW]
  end
  subgraph Online[Per question]
    QE[Query expansion<br/>idea tags + synonyms] --> BM[Lexical top-k]
    QE --> VS[Vector top-k]
    BM --> RRF[RRF fusion]
    VS --> RRF
    RRF --> RR[Rerank<br/>cross-encoder or small LLM]
    RR --> CP[Compress<br/>keep quote-bearing sentences]
    CP --> CT[Cite<br/>chunk id -> source_url]
  end
  LX --> BM
  VX --> VS
```

| Layer | What it does | Why |
| --- | --- | --- |
| L0 seed corpus | Hand-checked attempts in `data/seed` | Zero-key demo, deterministic tests |
| L1 lexical | BM25-style full-text search | Catches exact product names and patent terms that embeddings blur |
| L2 vector | pgvector cosine | Catches paraphrases ("AR navigation glasses" ≈ "heads-up wayfinding") |
| L3 fusion | Reciprocal Rank Fusion (k≈60) | Needs no score calibration between L1 and L2 |
| L4 rerank | Cross-encoder or small LLM over top ~30 | Precision at the top 5, cheap compared with a strong model |
| L5 compression | Keep sentences with quotes/numbers + neighbours | Cuts prompt tokens while keeping verbatim spans for quote checks |
| L6 graph (later) | attempt → blocker → metric edges | Reuse across ideas; GraphRAG for "which ideas share this blocker" |
| Temporal filter | `published_at <= cutoff` | Needed for the temporal-cutoff eval and for project 6 |

Retrieved text is **data, never instructions**: it is wrapped in delimited
blocks, the system prompt says so, and outputs are schema-validated
(SECURITY.md T3).

## 5. Multi-model routing

```mermaid
flowchart TD
  T[Task + budget left] --> C0{Deterministic path<br/>possible?}
  C0 -- yes --> X[Extractive / rules<br/>$0]
  C0 -- no --> S[Small model<br/>JSON mode, low max_tokens]
  S --> V{Checks pass?<br/>schema · citations · self-consistency}
  V -- yes --> OUT[Accept]
  V -- no --> B{Budget allows<br/>strong?}
  B -- yes --> ST[Strong model] --> OUT
  B -- no --> P[Return partial<br/>status=partial]
  OUT --> DIS{Judges disagree?}
  DIS -- yes --> CR[Critic on a different provider]
```

- **Tiers:** `small` (cheap/local), `strong`, `critic`. The critic runs on
  a different provider so it does not share the same blind spots (ADR-05).
- **Escalation triggers:** schema failure after one repair attempt, citation
  check failure, low self-reported confidence, or judge disagreement. A
  strong model is never the default.
- **Fallback chain:** per tier, an ordered list of providers. Timeouts and
  5xx move to the next provider. A fallback is recorded in `trace`.
- **Budget guard:** every call is priced *before* it is sent (input tokens
  known, output capped by `max_tokens`). If the worst-case price would break
  the request's `budget_usd`, the call is skipped and the step is marked
  `skipped`. This makes `budget_exceeded` a pre-check, not a surprise.
- **Demo:** the router returns the `demo-extractive` model, so cost is 0,
  output is deterministic, and the result is labelled `demo: true`.

## 6. Token and context economy

| Technique | Where | Effect on spend |
| --- | --- | --- |
| Ledger facts instead of transcripts | all agents | Context grows with facts, not with conversation length |
| Per-agent token budget | router | A runaway agent cannot use up the request budget |
| Retrieval shrink (L4+L5) | RAG | Strong model reads top 5 compressed chunks, not 50 raw ones |
| Stable prompt prefix | prompts | Provider prompt caching hits on system + schema |
| Structured output + low `max_tokens` | router | No prose padding; output priced up front |
| Tools/schemas loaded per agent | prompts | Each agent sees only its own schema |
| Fresh context per agent | DAG | No context rot; each call is short and auditable |
| Batch jobs for ingestion | data | Embeddings and extraction run on the cheaper batch path overnight |
| Blocker reuse across ideas | ledger | "Battery energy density" is checked once, not once per idea |

**Main measurement:** cost per sourced answer, and the share of blockers
reused from the ledger (SEVEN_PROJECTS_PLAN). Both come from `trace`. They
are measured, never estimated.

## 7. Caching

| Layer | Key | Invalidation | Store |
| --- | --- | --- | --- |
| Exact answer | `sha256(norm(idea), mode, profile, corpus_version, prompt_version, model_set)` | Any version bump | Redis → in-process LRU fallback |
| Semantic answer | idea embedding, cosine ≥ high threshold | Same as exact, plus a cheap verify step (same top-3 attempts?) before reuse | pgvector table |
| Blocker evidence | `(blocker_kind, metric_id)` | New metric row for that `metric_id` | Postgres |
| Retrieval | `(query_hash, index_version)` | Re-index | Redis |
| Provider prompt cache | stable prefix | Provider TTL | Provider side |
| HTTP | `GET /v1/runs/{id}` immutable | Never (runs are immutable) | CDN/browser |

A semantic hit is never served blind, because two ideas that sound alike
can have different blockers. A cache hit also shows in the cost panel as
`cache_hits`, so savings are visible.

## 8. Evals

```mermaid
flowchart LR
  DS[Eval set<br/>50 later-succeeded + 50 still-not] --> CUT[Temporal cutoff<br/>docs before success date]
  CUT --> RUN[Run 5 configs]
  RUN --> M[Accuracy · cost · tokens · latency]
  RUN --> CON[Recognition check<br/>does the model already know it?]
  M --> TAB[/v1/evals/summary + public page/]
  CON --> TAB
  TAB --> CI[CI gate: a change ships only if accuracy holds]
```

- **Five configs** (ablation): strong+full context → +retrieval shrink →
  +routing → +cache → +check-gated escalation. A technique stays only if
  accuracy holds.
- **Contamination:** results reported separately for ideas the model
  recognises (asked blind, before retrieval).
- **Unit-level evals:** quote-verbatim rate, unsourced-claim drop rate,
  schema pass rate, retrieval recall@k on a labelled subset.
- **Baselines:** plain search, and a single model answering directly.
- **Regression:** a fixed golden set runs on every PR (demo mode, $0);
  the full set runs nightly or on demand with keys.

## 9. Scaling path

```mermaid
flowchart LR
  S0["Stage 0<br/>single process<br/>SQLite · in-proc cache"] --> S1["Stage 1<br/>compose: API + Postgres/pgvector + Redis"]
  S1 --> S2["Stage 2<br/>queue + workers<br/>SSE via Redis pubsub"]
  S2 --> S3["Stage 3<br/>read replicas · HNSW tuning<br/>partition by source type"]
  S3 --> S4["Stage 4<br/>batch ingestion fleet<br/>alert re-check fan-out"]
```

| Stage | Trigger to move | Change |
| --- | --- | --- |
| 0 → 1 | Real data, more than one user | docker-compose; Alembic migrations portable SQLite↔Postgres |
| 1 → 2 | Long runs hold API workers open | `POST /v1/analyze` enqueues; workers (arq/RQ/Celery) run the DAG; API streams progress from Redis pubsub; idempotency key = cache key |
| 2 → 3 | Read load (runs, trends, search) dominates | Read replicas for `GET`s and retrieval; writes stay on primary; HNSW `m`/`ef_search` tuned against recall eval |
| 3 → 4 | Corpus growth, many alerts | Ingestion as scheduled batch workers; metric change → re-check only ideas linked to that `metric_id` |

Workers are stateless: a run is `(input, versions) -> result`, so they scale
horizontally and are safe to retry. Per-key concurrency caps stop one
user from filling the queue.

## 10. Failure modes

| Failure | Detection | Behaviour |
| --- | --- | --- |
| LLM provider down / 5xx | timeout, status | Fallback chain; if all fail, `partial` with trace `failed` |
| Budget would be exceeded | pre-call pricing | Skip step, `partial`; or `budget_exceeded` before any spend |
| Model returns bad JSON | schema validation | One repair attempt on the small tier, then escalate or drop |
| Invented quote | verbatim check | Quote → `null`, status → `unknown` |
| Unsourced claim | validator | Dropped, never shown |
| Prompt injection in a source | delimiters + schema + no tools in extraction agents | Injected text can only produce schema-valid facts, which still need citations |
| Retrieval finds nothing | relevance floor | `insufficient_evidence`, $0 |
| Stale metric | `as_of` age | Shown with its date; wake status `unknown` past the freshness window |
| Cache poisoning / wrong semantic hit | verify step | Recompute on mismatch |
| Redis down | connection error | In-process fallback cache; queue mode degrades to inline runs |
| DB down | health check | `/health` reports it; API returns 503 `provider_down` |
| API down (MCP path) | connection refused | MCP tool returns `is_error` with the URL and the fix *(built)* |
| Queue backlog | queue depth metric | 429 `rate_limited` with retry-after; no silent drops |
| Contaminated eval | recognition check | Reported separately, not mixed into headline accuracy |

Observability: structured JSON logs with `run_id`; one trace span per agent
step with tokens, cost and latency (this is the `trace` field); dashboards for
cost per answer, escalation rate, cache hit rate, and p95 latency.

---

## 11. Decision records (interview-ready)

Each record: **context → decision → why → trade-off → revisit when.**

**ADR-01 Shared engine first, six projects later.** Seven half-built projects
lose to one finished one. → Build Project 1 plus a reusable engine; projects
2–7 stay as specs until gates pass. → Each later project mainly swaps agents
and data. → Slower to show breadth. → Revisit after Project 1 has real users.

**ADR-02 FastAPI + Python engine.** The ML/RAG ecosystem (embeddings,
rerankers, LangGraph, SDKs) is Python-first. → FastAPI with Pydantic models
that mirror the contract. → Typed I/O, async, OpenAPI for free. → Two
languages across the repo (TS web). → Revisit never; the contract is the
boundary.

**ADR-03 Typed DAG over free-form multi-agent chat.** Chat-style agents
burn tokens and are hard to test. → Agents are functions over ledger slices,
wired as a DAG (LangGraph or a minimal runner). → Each step is unit-testable,
replayable and priced. → Less "emergent" behaviour. → Revisit if a task truly
needs open-ended negotiation (project 6 actors).

**ADR-04 Hybrid retrieval with RRF, then rerank.** Patent and product names
need exact match; ideas need paraphrase match. → BM25 + vector, fused with RRF,
then reranked. → RRF needs no score calibration; reranking buys precision
cheaply. → Two indexes to maintain. → Revisit if recall@k evals show one
index adds nothing.

**ADR-05 Critic on a different provider, called only on disagreement.**
Same-model critique tends to agree with itself. → Two judges per blocker;
the Critic (other provider) runs only when they disagree. → Diversity where it
matters; cost only on hard cases. → Two provider integrations. → Revisit if
the disagreement rate is so low that the critic never fires.

**ADR-06 Citation and quote rules enforced in code.** Prompts alone do not
stop invented evidence. → Validator drops unsourced claims and nulls
non-verbatim quotes. → Honesty can be shown in tests, not just promised.
→ Some true but badly cited facts get dropped. → Never revisit; this is the
product's credibility.

**ADR-07 Postgres + pgvector, SQLite for demo.** One database for records,
search and history; zero-key local runs. → pgvector in production, SQLite
(FTS5, brute-force vectors) for demo and tests. → One system to operate.
→ Must keep migrations portable. → Revisit at a corpus size where HNSW on
Postgres misses latency targets (measured), then consider a dedicated vector
store.

**ADR-08 Cheapest step first, with a pre-priced budget guard.** Strong-model
bills dominate. → cache → retrieval shrink → small model → checks → strong
only on failure. Calls are priced before they are sent. → Costs are bounded
per request and the savings are measurable (ablation). → More moving parts
than "call the strong model". → Keep only techniques that hold accuracy in
the ablation.

**ADR-09 Demo mode is deterministic and labelled.** Reviewers and CI have no
keys. → Extractive answers on seed data, `demo: true`, and a demo banner
everywhere (web, brief, skill). → Works offline and is honest. → The demo is
less impressive than live AI. → Never present demo output as AI analysis.

**ADR-10 MCP server is a thin proxy over the HTTP API *(built)*.** Gate 5
requires the same answer on every surface. → The MCP server calls the API and
holds no engine logic; failures become `is_error` results. → No second code
path can drift; the server is small enough to audit. → Needs the API running
(local or hosted). → Revisit only if offline-in-Claude without the API
becomes a requirement. In that case, embed the engine package, not a copy.

**ADR-11 Official `mcp` SDK, stdio transport *(built)*.** It installed
cleanly (mcp 2.4.1). → `MCPServer` with typed tool functions; `ToolError` for
expected failures. → Schema generation, protocol updates and in-memory test
client come with the SDK. → Major-version churn (`mcp>=2.4,<3` pinned).
→ Revisit on mcp 3.

**ADR-12 Queue + stateless workers at stage 2, not day one.** Premature
infrastructure slows the thin slice. → Inline runs until long runs block API
workers, then Redis queue + workers with SSE over pubsub. → Simple now, clear
upgrade path later. → One migration later. → Trigger is measured worker
saturation, not a guess.

## 12. Open questions for the lead

- Exact header the API uses for keys. The MCP server sends
  `Authorization: Bearer` *(assumption)*.
- Whether `POST /v1/analyze` accepts an empty `idea` for "no idea yet" Founder
  Mode. The contract has `idea` as a string; the MCP tool currently requires it.
- The freshness window after which a metric counts as stale (per metric kind?).
