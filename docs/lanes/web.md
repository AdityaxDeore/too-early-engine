You are the WEB lane (Claude Opus, heavy) for Too Early Engine.
Read CLAUDE.md, docs/MASTER_PLAN.md, docs/CONTRACTS.md.
Ownership ONLY: apps/web. Do not touch other folders.
Activate skills: frontend-design, taste-skill, hallmark, gsap-core,
gsap-scrolltrigger, gsap-react, make-interfaces-feel-better,
web-design-guidelines, react-best-practices. Follow hallmark floor rules;
run sloplint (node ~/.claude-kick/skills/hallmark/scripts/sloplint.mjs)
on changed files and fix FAILs.

Build apps/web: Next.js (App Router) + TypeScript strict + Tailwind.
Product feel: interactive like a great portfolio, 3D where it earns it,
answer loads before effects. Distinct identity grounded in the subject:
time, dormancy, wake-up — an idea sleeping under ice / a timeline waking.
Avoid generic AI SaaS look, purple-blue gradients, card-in-card, emoji icons.
Design tokens in CSS variables; reduced-motion respected; mobile-first
responsive; keyboard focus visible; PWA manifest.

Features:
- Hero: idea input (verdict mode) + Founder Mode toggle with 5-question
  profile; example ideas; submit calls POST {NEXT_PUBLIC_API_URL}/v1/analyze
  (default http://localhost:8000). If API unreachable, fall back to a
  bundled sample AnalysisResult clearly labelled "sample data — start the
  API for live analysis". Never present sample as live.
- Live agent trace visualisation (steps lighting up), verdict panel with
  confidence, counterargument.
- Interactive 3D timeline (three.js, direct — no heavy wrapper if avoidable):
  attempts as points along time, blocker status colours, drag/orbit light,
  click attempt -> detail. Graceful 2D fallback / reduced motion / no WebGL.
  Keep bundle sane: dynamic import three only on result view.
- Blockers board: cleared/almost/still blocked with quote + evidence link.
- Wake conditions with progress feel; alert signup form (POST /v1/alerts,
  handle offline gracefully).
- Competitors + Founder brief view with copy/export markdown button.
- Live cost panel: models, tokens, cost, saved, cache hits, latency —
  this is a headline feature, make it beautiful and legible.
- GSAP scroll reveals (one orchestrated moment, not fade-up everywhere).
Types in lib/types.ts mirroring CONTRACTS exactly. npm install, npm run
build must pass. Commit on branch feat/web-3d. Final report per CLAUDE.md
incl build result + sloplint result.
