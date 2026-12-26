# evals/ — temporal-cutoff accuracy and cost ablation

## What is measured
**Question:** given only what was knowable at a cutoff year, does the engine
label an idea correctly (`now` / `almost` / `too_early` / …)?

`cases.json` (version 2) has 36 cases, mostly in pairs: the same idea at an early cutoff
(e.g. e-reader, 1998 → `too_early`) and a late one (2006 → `now`). Each case
lists its later-history evidence with source URLs. That evidence has to match
the seed corpus, and a test enforces it.

Label rule (applied mechanically, stored in `cases.json`):
- `now`: a comparable product launched ≤2 years after the cutoff and succeeded.
- `almost`: the first success came 3–5 years after the cutoff.
- `too_early`: every notable attempt in the 5 years after the cutoff failed or
  was discontinued; success came later or hasn't come.

**Recognition contamination.** Models have read about the iPad and the
Kindle. If an idea text clearly points to a famous outcome, a right answer may
be recall rather than reasoning. Each case carries an annotator flag
`recognition_contamination`, and reports show accuracy on the `false` subset
(`n_low_contamination`) separately. That subset has 14 cases (9 in version 1, plus 5 added in version 2).
Version 2 added satellite radio (XM, launched 2001-09-25), online cash
(DigiCash 1994 trial, bankrupt 1998 → PayPal 1999) and 3D TV (sets sold from
2010, last major makers stopped in 2017). Each outcome was read from the
cited Wikipedia page, and a test checks every `expected_label` against the
label rule. Version-1 numbers are not comparable with version 2.
Contamination-free claims need fresh cases whose outcome resolves after the
model's training cutoff.

## Callable contract
`analyze(idea: str, cutoff_year: int) -> AnalysisResult` (the dict from
`docs/CONTRACTS.md`). It must only use evidence dated ≤ `cutoff_year`. The
runner scores:
- exact accuracy, directional accuracy (early vs ready), abstain rate
- schema validity: valid label, every attempt sourced, quotes null-or-string
- cost and tokens from `cost_panel`, cache hits
- latency as **wall clock measured by the runner**, not self-reported

A callable that raises counts as a wrong, schema-invalid answer, so failures
show up in the numbers.

## Cost ablation (SEVEN_PROJECTS_PLAN "Proving the savings")
`ablation.py` runs the same cases under five cumulative configs:
`1_strong_only → 2_retrieval_shrink → 3_routing → 4_cache → 5_checks`.
Pass a factory `factory(AblationConfig) -> analyze` and you get
`reports/ablation.json` and `reports/ablation.md` (gitignored). Each config
row has accuracy, cost, tokens, p50/p95 latency, and deltas vs strong-only.
`accuracy_holds` is true only when accuracy stays within `tolerance` (default
0.02) of the baseline. A technique stays only if accuracy holds.

`repeats` (default 2) asks every question twice, so the cache config sees
exactly one hit per case. The cache savings depend on that choice. Report it
next to any number.

## Offline smoke (CI)
```
python -m evals.ablation --stub     # writes evals/reports/ablation.{json,md}
python -m evals.runner --stub       # per-case scores, strong-only config
```
`stub.py` is a deterministic keyword rule over seed attempts dated ≤ cutoff.
Its token counts are its own estimate (chars/4). Its prices come from sourced
launch prices in `data/seed/metrics.json` (GPT-4o mini as small, Claude 3.5
Sonnet as strong). Stub reports carry `demo: true` and a **STUB RUN** banner.
The stub's accuracy is deliberately untuned and low. It shows the harness
works. It says nothing about the engine.

## Honesty rules
1. Publish only numbers produced by a run of this harness against a named
   callable, together with the date, case count, repeats and tolerance.
2. Never quote stub numbers as model results, savings, or accuracy.
3. Never edit labels after seeing a model's answers. If the rule is wrong,
   fix the rule, re-label all cases, and bump `version`.
4. Report low-contamination accuracy next to headline accuracy.
