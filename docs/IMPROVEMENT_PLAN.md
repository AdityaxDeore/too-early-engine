# Improvement plan — audit of 27 Dec 2026

Self-audit of the integrated product (web, API, engine, DB setup). Taste rules
from `ui-toolkit/taste-skill` (house rules 1 to 9) were the UI yardstick;
Muse's brief (slop patterns, purposeful motion, DB docs that really work
offline) the critique lens. Baseline before changes: engine 97 passed, api 25
passed, web 45 passed, `tsc` clean, `next build` green, ruff clean.

## What is already good (do not redo)
- Not templated: committed cold-blue palette, Gloock display, one warm accent,
  states carry word and shape, hero shows the real 66-attempt seed record.
- 3D is honest: three.js loads lazily, pauses off-screen (IntersectionObserver),
  falls back to a flat list, respects reduced motion, list is the a11y control.
- Demo mode is deterministic and offline; no invented data found in the UI path.

## Findings, ranked
| # | Sev | Finding | Evidence |
|---|---|---|---|
| 1 | P0 | **Documented Postgres migration path could not work.** The image excluded `alembic.ini` and `migrations/`, so `alembic upgrade head` in the container failed. | `infra/api.Dockerfile` and `.dockerignore` before this change |
| 2 | P0 | **Schema ownership clash.** API start runs `create_all` on Postgres; a later `alembic upgrade head` then fails on existing tables (no `alembic_version`). Nothing said so. | `store.py` `init()`, README |
| 3 | P1 | Postgres unreachable from the host, yet README told operators to run Alembic from the host. | `docker-compose.yml` had no `ports` for postgres |
| 4 | P1 | `POSTGRES_PASSWORD` is spliced into a URL unescaped; `@`, `/`, `:` break the connection with an unhelpful error. | compose `DATABASE_URL` |
| 5 | P2 | Compose has never been run here (no Docker); only `docker compose config` in CI guards it. Now also static-tested. | no Docker on this host |
| 6 | P1 | Scroll motion is one moment (BlockersBoard). Verdict, cost, competitors, wake conditions and the hero record are static; the 3D scene has hover and drag but no scroll link. | grep `gsap`/`ScrollTrigger`: one file |
| 7 | P2 | Hero right side is empty above the fold on desktop; the record strip sits at the bottom. Composition, not a bug. | screenshot, 1440x900 |
| 8 | P2 | "Checking the API" status stays until the health call resolves; no timeout state shown. | nav in hero screenshot |
| 9 | P2 | Visual verification of the results state, mobile at 390px, was not obtained: headless screenshots of the tall results page did not render the results. Unverified, not claimed. | this session |

## Chunks, in order
1. **DB setup that works (P0 and P1, findings 1 to 5) — done in this pass.**
2. Scroll choreography (finding 6): one purposeful reveal per result section,
   verdict figure count-in, depth timeline camera tied to scroll progress;
   GSAP ScrollTrigger, `matchMedia` reduced-motion gate, content visible
   without script. Verify at 390 and 1440 in a real browser first.
3. Hero composition and API status timeout (7, 8).
4. Browser smoke at 390px in CI (9), extending `scripts/smoke_e2e.py`.

## Chunk 1 as implemented
- Image now ships `alembic.ini` and `migrations/`.
- Compose gains a one-shot `migrate` service (`alembic upgrade head`); the API
  waits for `service_completed_successfully`. Schema comes from migrations.
- Postgres published on `127.0.0.1:${POSTGRES_PORT:-5432}` only.
- README and `.env.example`: password rule, host-side Alembic command, the
  `alembic stamp head` recovery for finding 2, honest note that compose was not run here.
- `packages/engine/tests/test_deploy_files.py` guards the wiring; the Alembic
  CLI was run against SQLite from `packages/engine` as compose does.
- Not done: running real Postgres. Needs Docker; first thing to check on a Docker host.
