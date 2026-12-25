You are the DATA+EVALS lane (Claude Opus, heavy) for Too Early Engine.
Read CLAUDE.md, docs/MASTER_PLAN.md, docs/CONTRACTS.md, docs/SEVEN_PROJECTS_PLAN.md.
Ownership ONLY: data/, evals/. Do not touch other folders.

1. data/seed/attempts.json — 40+ REAL earlier attempts across domains
   (smart glasses, video calling, e-readers, tablets, VR, EVs, home
   automation, 3D TV, grocery delivery, social networks, wearables,
   voice assistants, drones, foldables, AI assistants, etc.). Each:
   name, year, type, outcome, summary (your words), idea_tags[],
   blockers[{kind,detail,quote|null}], source_url, source_title.
   quote ONLY if verbatim from that source and you are sure; else null.
   source_url must be a real, stable page (Wikipedia/company/news).
   Do not invent years/outcomes; well-known facts only.
2. data/seed/metrics.json — 15+ trend metrics (battery cost, compute,
   bandwidth, sensor cost, model cost...) each value+unit+as_of+source_url.
   Only values you can source confidently; otherwise omit the metric.
3. data/ingest/: OpenAlex client (works keyless polite pool, key via env),
   USPTO PatentsView client (key via env, graceful no-key skip), startup
   post-mortem registry loader; normalisers into seed schema; CLI
   `python -m data.ingest.openalex "query"` style; httpx, retries, cache
   to data/cache (gitignored), SSRF-safe (fixed API hosts only).
   requirements in data/requirements.txt.
4. evals/: temporal-cutoff eval set (ideas that later succeeded vs not,
   with cutoff year + expected label + recognition-contamination flag),
   runner that scores an AnalysisResult-producing callable, 5-config cost
   ablation harness per SEVEN_PROJECTS_PLAN (strong-only -> +retrieval
   shrink -> +routing -> +cache -> +checks) producing a markdown+JSON
   report with accuracy/cost/tokens/latency. Must run offline against a
   stub/demo callable so CI can smoke it. README explaining methodology
   and honesty rules (measured numbers only).
5. Tests (pytest, offline, mocked HTTP): schema validation of seed files
   (every row sourced, quotes null-or-string, years sane), ingest
   normalisers, eval scoring + ablation report generation. Run them.
Commit on branch feat/data-evals. Final report per CLAUDE.md with counts.
