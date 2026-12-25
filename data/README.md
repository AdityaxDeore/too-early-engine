# data/ — seed corpus and ingestion

## Seed (committed, offline, zero keys)
- `seed/attempts.json` — 61 earlier attempts (products, startups) across smart
  glasses, AR/VR, video calling, e-readers, tablets, smartphones, EVs, grocery
  and pet e-commerce, social networks, wearables, voice/AI assistants, drones,
  foldables, satellite internet, and more. Schema per `docs/CONTRACTS.md`.
- `seed/metrics.json` — 17 dated trend metrics (battery pack price, solar and
  wind LCOE, EV sales, internet users, supercomputer and chip scale, LLM token
  prices). Each has `value`, `unit`, `as_of`, `source_url`, `source_title`, and
  a `kind` matching blocker kinds so the engine can pair blockers with evidence.

Honesty rules for the seed:
- Every row has an https `source_url` (Wikipedia for attempts; publisher pages
  for metrics). Years and outcomes are well-known facts from that page.
- Summaries and blocker `detail`s are paraphrases. `quote` is `null` everywhere:
  nothing was verbatim-verified against the page, so nothing is quoted.
- `outcome: unknown` where the result is still open (e.g. Toyota Mirai, Galaxy Fold).
- A metric that couldn't be sourced was left out. LLM prices are launch prices
  on the dated announcement page, not current list prices.

## Ingest (`data/ingest/`)
| Module | Source | Key | CLI |
|---|---|---|---|
| `openalex.py` | OpenAlex works | none needed; `OPENALEX_API_KEY` optional, `OPENALEX_MAILTO` joins the polite pool | `python -m data.ingest.openalex "smart glasses" --before 2015` |
| `patentsview.py` | USPTO PatentSearch API | `USPTO_API_KEY` (no key → `{"status":"skipped"}`) | `python -m data.ingest.patentsview "heads-up display"` |
| `postmortems.py` | local CSV/JSON post-mortem registry | — | `python -m data.ingest.postmortems registry.csv` |

All normalisers output seed-schema rows. They **drop** rows that have no
source URL or year rather than filling them in. Ingested rows carry
`blockers: []` (papers/patents) or paraphrased registry reasons with
`quote: null`.

Safety (`http.py`): the client only talks to `api.openalex.org` and
`search.patentsview.org`; callers pass paths, not URLs; redirects are off;
429/5xx/transport errors retry with exponential backoff. Responses are cached
to `data/cache/` (gitignored, override with `TOO_EARLY_CACHE_DIR`), and API
keys are kept out of cache keys and files.

## Setup and tests
```
pip install -r data/requirements.txt
python -m pytest data/tests evals/tests -q
```
