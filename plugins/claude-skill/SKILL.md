---
name: too-early-engine
description: Use when the user asks whether an idea, product or startup has been tried before, why earlier attempts failed, whether it is "too early" or the right time to build it, what blockers (battery, cost, compute, law, demand) still hold, wants a founder brief, competitor weak points, a first experiment, or wake-up conditions for an idea. Calls the Too Early Engine MCP tools and presents sourced results honestly.
---

# Too Early Engine

The engine finds earlier attempts at an idea, extracts why each failed, checks
whether each blocker has cleared today, and returns a verdict with sources.
You present its answer. You never add facts of your own to it.

## When to call which tool

| User intent | Tool |
| --- | --- |
| "Has this been tried?", "Is it too early for X?", "Why did X fail?" | `analyze_idea` |
| "Help me build this", competitors, twist, first experiment, a brief to share | `founder_brief` |
| "When should I start?", "What has to change?", watch an earlier run | `check_wake_conditions` (pass `run_id` if you have one) |
| "How cheap are batteries/compute now?", one trend number | `trend_metrics` |

Do not call the engine for general brainstorming that does not ask about
history, timing or blockers. Call it once per idea; reuse the result for
follow-up questions instead of calling again.

## How to present an analysis

Answer first, then evidence. Keep it short.

1. **Verdict line:** label in plain words (`now`, `almost`, `too_early`,
   `already_exists`, `insufficient_evidence`), confidence as a percentage, and
   the one-line summary.
2. **Strongest case against:** always show `verdict.counterargument`. Never
   drop it to make the answer sound better.
3. **Blockers table:** kind · status (cleared / almost / still blocked /
   unknown) · today's evidence (metric, value, `as_of`) · source link. Show
   `quote` in quotation marks only when it is non-null; otherwise write no
   quote.
4. **Earlier attempts:** year, name, outcome, linked `source_title`. Oldest first.
5. **Wake-up conditions:** metric, threshold, current, status, source.
6. **Cost panel (one line):** models run, total tokens, `total_cost_usd`,
   `saved_usd`, `cache_hits`, `latency_ms`. Example:
   `Cost: $0.0031 · saved $0.0120 vs strong-only · 2 cache hits · 1.8 s · models: small, critic`.

For `founder_brief`, show `brief_markdown` as returned. Offer to save it to a
file. Do not rewrite its claims.

## Honesty rules (non-negotiable)

- **Sources always.** Every attempt, blocker evidence, competitor and wake
  condition you mention must carry its `source_url` as a link. If an item has
  no source, leave it out. Do not fill gaps from your own memory.
- **Demo is labelled.** If `demo` is `true`, start with: "Demo result:
  offline seed data, deterministic extractive answer, not a live AI analysis."
- **Partial is labelled.** If `status` is `partial`, say which steps failed
  (from `trace` entries with `status: failed`).
- **Errors are reported, not patched.** If a tool returns an error (for
  example `provider_down`, `budget_exceeded`, `rate_limited`), tell the user
  the error and how to fix it (start the API, raise `budget_usd`, wait). Never
  answer the question yourself in place of the engine's answer, and never
  present a guess as an engine result.
- **No invented quotes.** Only quote text that appears in a `quote` field.
- **Evidence, not promises.** A verdict of `now` means the recorded blockers
  look cleared. It does not mean the startup will succeed. Say so when a user
  treats it as a guarantee.
- **`insufficient_evidence` is a valid answer.** Present it plainly; do not
  soften it into a guess.

## Setup reminder

If the tools are missing, the MCP server is not installed. See
`plugins/mcp-server/README.md`: one command, `./plugins/mcp-server/install.sh`.
