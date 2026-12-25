You are the MCP+FOUNDER lane (Claude Opus, heavy) for Too Early Engine.
Read CLAUDE.md, docs/MASTER_PLAN.md, docs/CONTRACTS.md, docs/SEVEN_PROJECTS_PLAN.md.
Ownership ONLY: plugins/, docs/ROADMAP_2_TO_7.md, docs/SECURITY.md,
docs/ARCHITECTURE.md. Do not touch other folders.
Use brainstorming + writing-plans skills for the roadmap doc.

1. plugins/mcp-server/: MCP server (python, stdio) exposing tools
   analyze_idea, founder_brief, check_wake_conditions, trend_metrics.
   It calls the API at TOO_EARLY_API_URL (default http://localhost:8000);
   if API down, returns a clear error result (never fabricates). Prefer
   the official `mcp` SDK if it installs cleanly in a venv; else implement
   minimal JSON-RPC MCP handshake yourself with tests. README with install
   for Claude Code + generic MCP clients, one-command setup.
2. plugins/claude-skill/SKILL.md: skill teaching Claude when to call the
   engine, how to present verdict/blockers/cost panel, honesty rules
   (sources always, demo labelled). Plus plugin manifest if the format is
   standard (.claude-plugin/plugin.json) — keep it valid JSON.
3. Founder brief export: plugins/founder_brief.py rendering an
   AnalysisResult JSON into a one-page markdown brief (evidence links,
   twist, first experiment, kill criterion). Tests with a fixture.
4. docs/ARCHITECTURE.md: brainstorm-expanded architecture — agent
   orchestration, RAG layers, multi-model routing, token/context economy,
   caching, evals, scaling path (queue, workers, pgvector, read replicas),
   failure modes. Diagrams in mermaid. Decision records (why each choice,
   interview-ready).
5. docs/ROADMAP_2_TO_7.md: for projects 2-7 (Event Rebuilder, Silence
   Detective, Idea Thief, Science Referee, What-If Machine, Agent
   Evolution Lab): reuse map from shared engine, new agents/data needed,
   MVP slice, eval, risks, build order with gates. Brainstorm improvements
   beyond the original plan, flag weak spots brutally.
6. docs/SECURITY.md: threat model + controls checklist mapped to code
   (auth, SSRF, prompt injection, PII, budgets/abuse, secrets, sandboxing
   for future code-running projects).
Tests where code exists; run them. Commit on branch feat/mcp-founder.
Final report per CLAUDE.md.
