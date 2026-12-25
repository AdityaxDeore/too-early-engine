# Roadmap: projects 2–7 on the shared engine

25 Dec 2026 · owner: mcp-founder lane · status: proposal for the lead.
Sources: `docs/SEVEN_PROJECTS_PLAN.md`, `docs/MASTER_PLAN.md`,
`docs/ARCHITECTURE.md`. No project here starts until Project 1 passes
gate G0 (below). That rule comes from MASTER_PLAN.

**Goal:** turn each of projects 2–7 into a gated, eval-first build that
reuses the most it can from the Too Early Engine, and kill or reshape the
ones that will not pay off.

**Approach:** each project gets the same skeleton: reuse map → new agents and
data → MVP slice → eval → risks → kill criterion. Build order is set by
reuse and risk, not by the original numbering.

---

## 0. The brutal summary

| # | Project | Reuse from engine | Novelty (from plan) | Biggest weak spot | Recommendation |
| --- | --- | --- | --- | --- | --- |
| 4 | Idea Thief | High: same papers/patents, hybrid RAG, rerank, citations | Low–medium | Innoget pipeline is close; the Velcro-style test cases are famous, so the model may simply remember them | **Build next.** Win on eval honesty and forced cross-field variety |
| 3 | Silence Detective | Medium: RAG, GraphRAG, PII masking, two-sided check | Medium | "Learns what similar sets contain" needs a corpus of similar sets that you do not have | **Build second**, with doc-type templates first and learned expectations later |
| 5 | Science Referee | Medium: agentic RAG, router, budgets, evals | Low–medium | Running papers' code costs a lot and breaks for boring reasons (environment, missing data) | **Build third**, scoped to CPU-runnable CS papers with public code; needs the sandbox first |
| 2 | Event Rebuilder | Low: router, trace, cost panel, MCP shell only | Medium–high | Multimodal pipeline is almost all new; privacy and consent around filmed people | **Build fourth**, audio-first MVP, no vision until sync works |
| 6 | What-If Machine | Medium: temporal-cutoff RAG, evals, calibration | Low | MiroFish dominates simulation; calibration needs many resolved forecasts | **Reshape**: ship as a "what if this blocker had cleared in year X" feature of Project 1, not a standalone product |
| 7 | Agent Evolution Lab | Uses everyone's evals | Low | Population × tasks × LLM calls is very expensive; the visual angle is thin | **Reshape**: internal optimiser that tunes projects 1/3/4 prompts and routing under a budget; publish the gains |

The original order (2 → 7) puts the least-reused, most expensive project
(Event Rebuilder) first. Reordering by reuse makes each project start
further ahead, which is the stated reason for building the engine first.

---

## 1. Shared engine reuse map

✓ = reuse as is · ◐ = reuse with extension · ✗ = new work · – = not needed

| Engine component (ARCHITECTURE §) | 2 Event | 3 Silence | 4 Thief | 5 Referee | 6 What-If | 7 Evolution |
| --- | --- | --- | --- | --- | --- | --- |
| Agent DAG runner + typed ledger (§3) | ◐ time-indexed facts | ◐ gap facts | ✓ | ◐ experiment facts | ◐ actor turns | ✓ evolves DAG configs |
| Hybrid RAG, RRF, rerank (§4) | ✗ multimodal index | ✓ | ✓ + analogy abstraction | ✓ | ✓ | – |
| Temporal filter (§4) | ◐ by timestamp | – | – | – | ✓ core | – |
| GraphRAG layer (§4 L6) | – | ✗ build here first | ◐ field graph | – | ◐ actor graph | – |
| Model router + fallback + critic (§5) | ◐ + vision/ASR tiers | ✓ | ✓ | ✓ | ✓ mixed cast | ✓ is the search space |
| Budget guard, pre-pricing (§5) | ✓ | ✓ | ✓ | ◐ + compute budget | ✓ | ◐ run-level budget |
| Caches (§7) | ◐ per-frame fingerprint | ✓ file fingerprint | ✓ | ◐ experiment memo | ✓ branch merge | ✓ eval memo |
| Citation/quote enforcement | ◐ cite timestamps | ✓ | ✓ | ✓ | ✓ no invented quotes | – |
| Prompt-injection defence | ✓ (OCR/ASR text) | ✓ user docs | ✓ | ✓ paper text + code | ✓ | ✓ |
| PII masking | ◐ + no faces | ✓ critical | – | – | ✓ real people | – |
| Sandbox (SECURITY §6) | – | – | ◐ physics calc | ✗ **build here** | – | ◐ if agents run code |
| Eval harness + ablation (§8) | ◐ timing error | ◐ gap recall | ✓ | ✓ | ✓ calibration | ✓ core |
| Trace + cost panel | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| API shell (auth, limits, SSE, queue) | ◐ uploads | ◐ uploads | ✓ | ◐ long jobs | ✓ | ◐ long jobs |
| MCP server + skill pattern *(built)* | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Web shell (answer-first, cost panel) | ◐ multi-video player | ◐ doc map | ◐ field galaxy | ◐ courtroom | ◐ branch tree | ◐ lineage view |

**Prerequisite refactor (before any project 2–7 work):** the engine must
expose agents as registered specs (`AgentSpec{name, input_schema,
output_schema, tier, budget_share}`) and a generic ledger
(`Fact{kind, payload, source_ref, produced_by}`). If Too Early's agent names
are hard-coded in the DAG, every later project is a fork. That is the
biggest structural risk in the whole roadmap.

The MCP pattern generalises: one stdio server per project, a thin proxy, the
same error rules. Template: `plugins/mcp-server/`.

---

## 2. Per-project specs

### Project 4: Idea Thief (build next)

- **Reuse:** papers (OpenAlex), patents (PatentsView), hybrid RAG, rerank,
  router, citations, evals, MCP.
- **New agents:** Abstractor (domain words → functional pattern),
  Explorer (search per target field), Translator (pattern → concrete design
  in the user's field), Physics Checker (order-of-magnitude maths **in code**),
  Critic (blind scoring of analogies).
- **New data:** a "problem fingerprint" per document (function, constraint,
  mechanism), built offline by batch jobs. Field labels from OpenAlex
  concepts and patent CPC classes. Biology strategies: check the licence of
  any biomimicry corpus before ingesting. Unchecked licence = not ingested.
- **MVP slice:** text problem in → 3 analogies from 3 different fields, each
  with a source link and a one-line mechanism. No simulation.
- **Eval:** hide known cross-field inventions and measure rediscovery in the
  top 5. **Weak spot:** famous cases (Velcro, kingfisher-nose train) are in
  every model's training data. Reuse the recognition check from Project 1, and
  build an obscure-case set from patent citations across CPC sections, where
  the citing patent is in a different section from the cited one.
- **Risks:** analogies that sound clever but are physically wrong (Physics
  Checker gate); five versions of one idea (forced field diversity in rerank).
- **Beyond the plan:** use cross-section patent citations as *training
  pairs* for the planned reranker. That gives free labelled data, and it is the
  "trained part" the plan asks for.
- **Kill criterion:** rediscovery on the obscure set is no better than
  plain embedding search. Then the agents add cost, not value.

### Project 3: Silence Detective (build second)

- **Reuse:** RAG, file-fingerprint cache, PII masking, two-sided
  check (same shape as Judge/Critic), MCP ("what is missing from this folder?").
- **New agents:** Mapper (entities, dates, promises → graph), Expectation
  Builder, Gap Hunter (rules first: date gaps, broken numbering, unanswered
  requests), Innocent Explainer, Judge.
- **New data:** document-type expectation templates (project report, contract,
  audit pack) written by hand first. **Weak spot:** the plan says it works
  "without a list, by learning what similar document sets normally contain".
  That needs a corpus of similar sets, which you do not have on day one. MVP
  uses templates plus internal consistency ("the report cites test T-4; T-4
  never appears"). Learned expectations come after users contribute sets.
- **MVP slice:** upload ≤ N PDFs → graph → rule-based gaps + LLM gaps that
  survive the Innocent Explainer, each pointing to the exact passage that
  creates the expectation.
- **Eval:** remove known documents from complete sets and measure recall
  and false alarms per 100 pages. AbsenceBench tests omission inside one
  known document, which is a different task. Use it as a sub-test only.
- **Risks:** user documents are the most sensitive data in the roadmap.
  Local-model default, masking before any outside API, retention limit,
  delete on request (SECURITY §5). Wording rule: "not found", never "hidden".
- **Kill criterion:** false alarms outnumber correct gaps on the eval set
  after the two-sided check.

### Project 5: Science Referee (build third, after the sandbox)

- **Reuse:** agentic RAG over papers, router, budget guard, evals, MCP
  ("two arXiv links, who is right?").
- **New agents:** Claim Reader, Difference Finder (outputs a diff table:
  data, preprocessing, hyperparameters, metric, seeds), Experiment Designer,
  Runner (sandbox only), Statistician (plain stats code, not an LLM).
- **New infra:** sandbox (SECURITY §6) with no network, CPU/memory/time
  caps, and an experiment memo cache keyed by (code hash, data hash, config).
- **MVP slice:** the **diff table alone**, with no code execution. It is
  useful on its own, cheap, and easy to eval. Execution comes next, only for
  papers with public code, public small datasets, and CPU runtimes within the
  budget.
- **Eval:** disagreements already settled by later papers. Score = settled
  correctly within budget. "Too expensive to settle" counts as correct
  abstention when the true settlement needed more compute.
- **Weak spot:** most reproductions fail for environment reasons, not
  science reasons. Track a separate "failed to reproduce baseline" outcome
  so the system never reports an environment bug as a scientific verdict.
- **Kill criterion:** the share of pairs that reach a runnable baseline
  inside the budget is too small to build a demo set. Then ship the diff
  table as the product.

### Project 2: Event Rebuilder (build fourth)

- **Reuse:** router (+ ASR/vision tiers), trace, cost panel, budget guard,
  MCP shell. Almost everything else is new.
- **New agents:** Synchroniser (audio cross-correlation, classical DSP, no
  LLM), Observer, Timeline Builder, Conflict Checker, Answerer.
- **New data/infra:** upload pipeline, ffmpeg, local ASR, scene-change and
  loudness detection, a time-indexed multimodal store (event → scene →
  moment → frame).
- **MVP slice:** audio-only. Sync clips, transcribe, answer "what was said
  just before X" with a timestamp per clip. Vision is added only after sync
  error is measured.
- **Eval:** several phones filming a visible clock. Measure timing error and
  frames sent to the AI per total frames. Clips that cannot be placed are
  "not placed", never guessed.
- **Risks:** consent and privacy of people filmed (no face recognition, no
  naming strangers, strip GPS/EXIF, retention limit); compute cost; large
  uploads (size caps, resumable upload).
- **Weak spot:** "no complete tool found" was a 25 Dec 2026 search. Audio
  sync of multi-camera footage is well established in video editing tools,
  so the novelty is the question-answering timeline, not the sync. Say so.
- **Kill criterion:** audio-only MVP cannot place a majority of clips at the
  test event.

### Project 6: What-If Machine (reshape)

- **Reuse:** temporal-cutoff RAG (already built for Project 1 evals),
  router (mixed cast), evals, no-invented-quotes rule.
- **Weak spot (brutal):** novelty rated low, a dominant competitor, and
  calibration needs a large pool of resolved forecasts before any accuracy
  claim means anything. As a standalone it will read as a toy.
- **Reshape:** add a **counterfactual blocker** view to Project 1: "if
  battery density had reached today's value in 2013, which attempts would the
  ledger mark as unblocked?" It reuses the ledger and metrics directly, needs
  no actor simulation, and makes Project 1 more distinctive.
- **If built standalone anyway:** MVP = one event type with many resolved
  cases (product launch slips). Eval = Brier score against a base-rate guess
  on events after the model's training cutoff. Safety: no election
  predictions, no invented quotes from real people.
- **Kill criterion:** it does not beat the base-rate guess on post-cutoff
  events.

### Project 7: Agent Evolution Lab (reshape, last)

- **Reuse:** every project's eval set and trace. It cannot exist before them.
- **Weak spot (brutal):** each generation costs population × tasks × calls,
  and EvoAgentX-style tools already exist. A visual skin is not enough.
- **Reshape:** an internal optimiser. Its search space is prompt variants,
  router thresholds, retrieval k and rerank depth. Its fitness is accuracy
  at a fixed cost, measured on the held-out eval sets of projects 1, 3 and 4.
  Output: a published lineage ("this change gave +x accuracy at −y cost"),
  using measured numbers only.
- **MVP slice:** a grid or evolutionary search over router thresholds for
  Project 1 under a hard dollar cap, plus a lineage report.
- **Eval:** winning config vs hand-tuned config on a held-out split that
  neither used.
- **Kill criterion:** the winner does not beat the hand-tuned config on the
  held-out split. Then it is overfitting, not evolving.

---

## 3. Build order with gates

Plan-style: every gate is a checklist with a checkable result. A gate
passes only when the Checker lane confirms each box with evidence (command
output, eval table, screenshot).

### G0: Project 1 is done (blocks everything below)

- [ ] MASTER_PLAN gates 1–6 checked
- [ ] Public accuracy page live, including misses
- [ ] Real users, with a target number set by Aditya before launch (not invented here)
- [ ] Prerequisite refactor: `AgentSpec` registry + generic `Fact` ledger merged; Too Early runs on it with tests green
- [ ] Sandbox design (SECURITY §6) reviewed

### Per-project gates (repeat for 4 → 3 → 5 → 2 → (6) → (7))

| Gate | Passes when | Evidence |
| --- | --- | --- |
| P0 Prior-art re-check | Fresh GitHub/web search on build day; novelty claim updated | Search log with date |
| P1 Eval first | Eval set + baseline numbers exist **before** agent code | `evals/<project>/` + baseline table |
| P2 Thin slice | MVP slice end to end on a fixed dataset, demo mode offline, tests green | Test command + exact pass counts |
| P3 Beats baseline | MVP beats the plain baseline on P1 eval at a recorded cost | Ablation table |
| P4 Safety | Project-specific controls from SECURITY.md checked | Checklist with code links |
| P5 Parity | Web, MCP and skill return the same result shape | Contract test |
| P6 Launch | Public demo + accuracy page | URL |

A failed kill criterion at P3 stops the project. It does not get "one more
agent".

### Order and why

1. **Idea Thief.** Highest reuse, same corpus, adds the trained reranker.
2. **Silence Detective.** Builds the GraphRAG layer and the private-data path
   that later projects reuse.
3. **Science Referee.** Builds the sandbox. Diff-table MVP ships even if
   execution is cut.
4. **Event Rebuilder.** Biggest new surface. By now uploads, privacy and the
   queue exist.
5. **What-If.** Counterfactual blocker feature in Project 1 any time after G0;
   standalone only with a clear reason.
6. **Agent Evolution Lab.** Needs three projects' eval sets.

---

## 4. Review focus (what most likely bites)

1. **Engine forking.** If the `AgentSpec`/ledger refactor is skipped, each
   project copies the engine and fixes stop flowing. G0 blocks on it.
2. **Contaminated evals.** Famous examples (Idea Thief, What-If) inflate
   scores. The recognition check is mandatory in every eval table.
3. **Sensitive uploads.** Silence Detective and Event Rebuilder take user
   files. Retention, masking and deletion must exist before the first public
   upload.
4. **Runaway compute.** Science Referee and Evolution Lab spend compute,
   not just tokens. Budgets must cover CPU time, not only USD per token.
5. **Scope creep through "advanced engineering" lists.** Each project's plan
   lists 6–8 techniques. Only those that pass the ablation stay. The rest are
   roadmap, not MVP.

## 5. Improvements beyond the original plan

- **Cross-project ledger:** Idea Thief analogies and Too Early blockers share
  `metric_id`s, so "battery density cleared" can trigger both a wake alert
  and new analogy candidates.
- **One eval page for all projects:** same columns (accuracy, cost per answer,
  tokens, latency, contamination), so the portfolio story is one table.
- **User corrections → eval cases** in every project (the plan has this only
  for Silence Detective).
- **MCP per project, one skill family:** each skill teaches the same honesty
  rules, so Claude presents all six projects consistently.
- **Abstention as a scored outcome everywhere:** "not found", "not placed",
  "too expensive to settle" and "insufficient evidence" are counted as correct
  when correct, so the systems are never rewarded for guessing.
