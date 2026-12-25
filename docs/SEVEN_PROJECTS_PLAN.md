# Seven AI projects: build plan

Dec 25, 2026

Build the Too Early Engine first. Most of its core is reused by the other five RAG projects, so each later project starts further ahead.

## The seven projects

| Order | Project | One-line promise | Closest existing project | How new |
| --- | --- | --- | --- | --- |
| 1 | Too Early Engine | Helps founders find ideas that failed too early, beat the competition and know when to start | [Before Its Time](https://github.com/getika5086/Before-Its-Time) | Medium |
| 2 | Event Rebuilder | Turns many phone videos of one event into one timeline you can question | No complete tool found | Medium to high |
| 3 | Silence Detective | Finds what should be in a set of documents but is not | [Missing AI](https://github.com/ungaaaabungaaa/missing-ai) | Medium |
| 4 | Idea Thief | Solves an engineering problem with an answer from another field | [Innoget pipeline](https://github.com/alexandermprofumo-rgb/innoget-pipeline) | Low to medium |
| 5 | Science Referee | Settles a disagreement between two papers by running the test | [Contradictome](https://github.com/SaraKebir/contradictome) | Low to medium |
| 6 | What-If Machine | Replays an event with one change and scores its own accuracy | [MiroFish](https://github.com/666ghj/MiroFish) | Low |
| 7 | Agent Evolution Lab | Breeds better AI agent teams through competition | [EvoAgentX](https://github.com/EvoAgentX/EvoAgentX) | Low |

The ratings come from GitHub and web searches on 25 December 2026. A private or badly named project could still have been missed.

## How RAG works in each project

RAG is one layer of projects 1 to 6: each one searches real sources first, then answers only from what it found.

| Project | What it searches | Type of RAG | What it answers |
| --- | --- | --- | --- |
| 1. Too Early Engine | Old patents, papers, failed startups | Hybrid search and GraphRAG | Can this idea work today? |
| 2. Event Rebuilder | Video frames, speech and sounds | Multimodal and time-based RAG | What happened, and when? |
| 3. Silence Detective | Your own set of documents | GraphRAG | What is missing? |
| 4. Idea Thief | Papers and patents from other fields | Analogy search with reranking | Who already solved this elsewhere? |
| 5. Science Referee | Two papers, their code and related work | Agentic RAG | Why do they disagree? |
| 6. What-If Machine | Dated records of a past event | Time-limited RAG | What could have happened instead? |

Every project uses the same quality checks: did it find the right source, does the source support the answer, and does it say “not found” when nothing fits.

## Advanced AI engineering in every project

All six projects share a system that controls cost, context and quality.

*Diagram: The expensive model is the last step, not the first (path of one question · cheapest step first)*

+ New question · Budget is set here
+ Already answered? · Checks saved results
+ Reuse it · If sources are unchanged
+ Find and shrink context · Only the useful passages
+ Small model tries · Cheap or local
+ Checks pass? · Sources, format, doubt
+ Strong model (highlighted) · Hard cases only
+ Answer with sources · Saved for next time
+ New question → Already answered?
+ Already answered? → Reuse it: yes
+ Already answered? → Find and shrink context: no
+ Find and shrink context → Small model tries
+ Small model tries → Checks pass?
+ Checks pass? → Strong model: no
+ Strong model → Answer with sources
+ Checks pass? → Answer with sources: yes

| Area | Techniques | What it proves |
| --- | --- | --- |
| Multiple AIs | Routing by difficulty, fallback when a provider fails, a second model as checker | You can design multi-model systems |
| Fewer tokens | Prompt caching, short structured messages, output limits, tools loaded only when needed | You understand how tokens cost money |
| Better context | Token budget per agent, reranking, compression, layered summaries, fresh context for each agent | You can do context engineering |
| Lower cost | Saved answers, batch jobs, small local models, a spending limit per question | You can run AI at scale |
| Speed | Parallel agents, live streaming, early stopping | You can build responsive products |
| Quality | Source checks, answer scoring, automatic tests on every change | You can prove it works |
| Safety | Protection from hidden instructions in documents, sandboxed code, private data masking | You can ship responsibly |
| Monitoring | A trace of every step, with tokens, time and cost | You can find and fix problems |

### The live cost panel

Every answer shows which models ran, how many tokens were used, what it cost and what was saved. Few student projects show this, and it makes a strong demo.

### Proving the savings

Run the same 100 questions in five versions and publish the results:

1. One strong model with full context
2. Add better search and smaller context
3. Add routing to small models
4. Add caching and saved answers
5. Add checks that call the strong model only when needed

For each version, record accuracy, cost, tokens and speed. A technique stays only if accuracy holds. Use these measured numbers on a resume, never estimates.

## The shared engine

Build the core once, then change mainly the agents and data for each project.

*Diagram: Every way in uses the same engine (shared engine · 5 layers)*

+ Website and phone app · Next.js, for everyone
+ Plugin and skill · Claude and Antigravity
+ Public API · For other developers
+ FastAPI and MCP server · Accounts, limits, live progress and job queue
+ LangGraph agents (highlighted) · The only layer that changes much between projects
+ RAG search · Words, meaning, reranking
+ Model router · Claude, Gemini, open models
+ Checks · Sources, accuracy, cost
+ PostgreSQL with pgvector, plus Redis · One main database for records, search and history
+ Website and phone app → FastAPI and MCP server
+ Plugin and skill → FastAPI and MCP server
+ Public API → FastAPI and MCP server
+ FastAPI and MCP server → LangGraph agents
+ LangGraph agents → RAG search
+ LangGraph agents → Model router
+ LangGraph agents → Checks
+ Model router → PostgreSQL with pgvector, plus Redis

- **Website:** interactive and animated like your portfolio, but the answer always loads before the effects. It also installs on a phone as an app.
- **Plugin:** connects Claude or Antigravity to the engine through MCP.
- **Skill:** teaches the AI when to use the engine and how to present its answer.
- **Easy start:** a public demo needs no key, and developers can run everything with Docker.

## Project 1: Too Early Engine

Type any idea. The engine finds who tried it before, why it failed, and whether that reason still holds today.

### What makes it different

Before Its Time already matches lapsed US patents against 9 technology trend curves and publishes the results as a fixed website. Its README says it has read two grant years so far. The Too Early Engine must do what that project does not:

- **Answer your own idea live**, instead of showing a fixed list.
- **Use three kinds of evidence:** patents, research papers and failed startups.
- **Set wake-up conditions.** Each idea gets measurable conditions, such as a battery reaching a certain energy density. You get an alert when they are met.
- **Work inside Claude and Antigravity**, not only on a website.
- **Publish its accuracy** on past ideas, including the ones it got wrong.

### What a user sees

1. Type “smart glasses for navigation” or paste a startup idea.
2. Watch the agents search, with each source appearing live.
3. Explore an interactive timeline of every earlier attempt.
4. Open any failure to see its blockers: cost, battery, computing power, law or demand.
5. See each blocker marked **cleared**, **almost** or **still blocked**, with a source.
6. Get a verdict, the strongest argument against it, and a button to set an alert.

### Founder Mode

Founder Mode helps someone who wants to build a startup, whether they have an idea or not.

**No idea yet**

1. Answer five short questions: skills, interests, budget, time and location.
2. Get five old ideas that failed for a reason that has now gone, matched to those answers.
3. Pick one, combine two, or ask for more.

**Already have an idea**

1. **Does it exist?** See live competitors, dead competitors and close matches, each with a source.
2. **Where are they weak?** See complaints, missing features, pricing gaps and ignored customers.
3. **How can yours be better?** Get three improvements, each tied to a real weakness.
4. **What is the surprising twist?** Get one new feature made possible by a recently cleared blocker.
5. **What should you test first?** Get a small experiment, who to ask, and the result that should make you stop.

The result is a one-page founder brief to share or hand to a coding agent. It shows evidence, not a promise that the startup will succeed.

| Extra agent | Job |
| --- | --- |
| Matchmaker | Fits old ideas to the founder |
| Competitor Analyst | Finds rivals and their weak points |
| Innovator | Suggests improvements and the twist |
| Experiment Coach | Designs the first cheap test |

Checking whether an idea exists is already common. [Idea Reality](https://github.com/mnemox-ai/idea-reality-mcp) scans GitHub and similar sites, and [idea-check](https://github.com/sakzgupzzz/idea-check) also looks at what died before. Founder Mode must therefore win on two things: starting from no idea, and basing every twist on a blocker that has cleared.

### The agents

| Agent | Job | Rule it must follow |
| --- | --- | --- |
| Historian | Finds earlier attempts | Every attempt needs a source link |
| Coroner | Extracts why each one failed | Must quote the source; no quote means “unknown” |
| Scout | Checks each blocker today | Needs a dated number, not an opinion |
| Critic | Argues why it will still fail | Uses a different AI model from the others |
| Judge | Gives the verdict and confidence | Cannot add new facts |

### Data

- **Papers:** [OpenAlex](https://developers.openalex.org/api-reference/authentication), with a free key that gives $1 of use a day.
- **Patents:** [USPTO PatentsView tables](https://www.uspto.gov/ip-policy/economic-research/patentsview/data), covering 1976 to today. A free login is needed.
- **Startups:** public post-mortems, stored as links and short summaries rather than copied text.
- **Trend curves:** a table of dated numbers, each with its source, that anyone can add to.

### Database

| Table | Holds |
| --- | --- |
| ideas | What the user asked |
| attempts | Earlier tries, with year, type and source |
| blockers | Why each attempt failed, with the exact quote |
| metrics | Dated technology numbers |
| wake\_conditions | The number that must be reached, and its current status |
| verdicts | Result, confidence and model versions |
| alerts | Who to tell when a condition is met |

### How accuracy is tested

- Pick 50 old ideas that later succeeded and 50 that still have not.
- Give the engine only documents from before the success.
- Compare it with plain search and with a single AI model.
- Report results separately for ideas the model already recognises. The [Wake-up Engine study](https://github.com/keyur140/wakeup-engine) found its model recognised 14 of 21 test papers, so this check matters.

### Advanced engineering

- **Blocker ledger:** agents share small structured facts, such as “battery, energy density, 2009, too low”, instead of long messages. This keeps every agent’s context short.
- **Reuse across ideas:** once a blocker such as battery cost is checked, every other idea with that blocker uses the same result until the number changes.
- **Debate only when needed:** two different AI models judge each blocker. The Critic is called only when they disagree.
- **Overnight reading:** patents and papers are processed in cheaper batch jobs, not while the user waits.
- **Smart alerts:** when a technology number changes, only the ideas linked to it are checked again.
- **Trained part:** fine-tune a small model to extract blockers, using answers corrected by people.
- **Main measurement:** cost per sourced answer, and the share of blockers reused from the ledger.

### Finished means

- [ ] A new idea gets a sourced answer from start to finish
- [ ] Every claim opens its source
- [ ] The website, plugin and skill return the same answer
- [ ] The accuracy page is public
- [ ] A new user can install it with one command

## Project 2: Event Rebuilder

Upload many videos of the same event and ask, “What happened just before the lights went out?” It answers with the exact moment from every angle.

- **Users:** college fests, sports teams, lab experiments, accident review and news teams.
- **How it works:** matches the sound across videos to line them up, describes each moment, then builds one shared timeline.
- **Agents:** Synchroniser, Observer, Timeline Builder, Conflict Checker and Answerer.
- **AI skills shown:** multimodal RAG, speech recognition, video understanding and time-based search.
- **Website:** all angles play together, with a timeline you can drag.
- **Plugin:** give Claude a folder of clips and ask questions about them.
- **Test:** film one event on several phones with a visible clock, then measure the timing error.
- **Hardest part:** clips with no shared sound. These are marked “not placed” instead of guessed.
- **Safety rule:** no face recognition and no naming of strangers.

### Advanced engineering

- **Cheap eyes first:** normal code finds scene changes, loud sounds and movement. AI looks only at those moments, not every frame.
- **Best angle once:** when five phones show the same moment, the clearest view is described and the others are only checked for differences.
- **Zoom on demand:** start with small, low-quality frames. Send a sharp crop only when the question needs it.
- **Layered memory:** event, scene, moment and frame. A question opens only the layer it needs.
- **Several AIs:** a local speech model, a small vision model for scanning, and a strong vision model for hard moments.
- **Conflict handling:** when two angles disagree, both are shown with a confidence level.
- **Main measurement:** frames sent to AI compared with total frames, and timing error.

## Project 3: Silence Detective

Upload a set of documents and it tells you what should be there but is not. For example, a project report may mention a safety test whose results never appear.

- **Users:** auditors, journalists, students checking reports, and teams handing over projects.
- **What is different:** Missing AI compares an answer with a list of instructions. This one works without a list, by learning what similar document sets normally contain.
- **How it works:** builds a map of people, dates and promises, then looks for broken links, date gaps and missing replies.
- **Agents:** Mapper, Expectation Builder, Gap Hunter, Innocent Explainer and Judge.
- **AI skills shown:** GraphRAG, entity matching and anomaly detection.
- **Website:** a map of the documents with glowing holes where something is missing.
- **Plugin:** ask Claude, “What is missing from this folder?”
- **Test:** remove known documents from complete sets and count how many it notices. [AbsenceBench](https://arxiv.org/pdf/2506.11440) is a public starting point.
- **Safety rule:** it reports “not found”, never “hidden on purpose”.

### Advanced engineering

- **Read once:** each file gets a fingerprint. Only new or changed files are read again.
- **Rules before AI:** database queries find missing dates, broken numbering and unanswered requests at almost no cost.
- **Send the map, not the files:** an agent receives a small part of the graph plus a few exact quotes, not whole documents.
- **Two-sided check:** one AI argues that something is missing, and a different AI looks for an innocent reason. Only gaps that survive are shown.
- **Private mode:** sensitive files use a local model, and names are masked before anything reaches an outside API.
- **Learning loop:** when a user marks a gap as wrong, it becomes a test case.
- **Main measurement:** correct gaps found for each false alarm, and tokens used per 100 pages.

## Project 4: Idea Thief

Describe an engineering problem and it finds a working answer from a completely different field.

- **Users:** engineering students, product designers and inventors.
- **What is different:** the Innoget pipeline turns expired patents into proposals for company challenges. This one is for anyone, covers nature as well as patents, and lets you test the borrowed idea in a small simulation.
- **How it works:** removes the field-specific words, so “stop ice forming on a drone wing” becomes “stop a solid sticking to a cold surface”. It then searches other fields for that pattern.
- **Agents:** Abstractor, Explorer, Translator, Physics Checker and Critic.
- **AI skills shown:** analogy search, hybrid RAG, reranking and safe code execution.
- **Website:** a galaxy of fields, with a bright line from your problem to its answer.
- **Plugin:** ask Claude for three answers from outside your field.
- **Test:** hide known cases, such as Velcro from plant burrs, and see if it finds the link again.
- **Reuse:** shares papers, patents and search with project 1.

### Advanced engineering

- **Problem fingerprints:** every paper and patent is stored as an abstract pattern in advance, so searching at question time is fast.
- **Three-step filter:** embeddings cut thousands of results to about 50, a reranker cuts them to 5, and the strong AI reads only those 5.
- **Forced variety:** results must come from different fields, so the answer is not five versions of one idea.
- **Maths in code:** forces, heat and size are calculated by a program, not guessed with tokens.
- **Trained part:** train a small embedding model or reranker on known cross-field inventions. This is real machine learning, beyond API calls.
- **Several AIs:** different models suggest analogies separately, and another scores them without knowing who wrote each one.
- **Main measurement:** known inventions rediscovered in the top 5, and cost per useful idea.

## Project 5: Science Referee

Give it two papers that disagree. It finds the reason, then runs the smallest test that could settle it.

- **Users:** research students, reviewers and AI engineers.
- **What is different:** Contradictome already designs a tie-breaker experiment. This one runs it, so it starts only with computer science papers that can be tested in code.
- **How it works:** lists every difference in data, settings and scoring, then changes one at a time until the results agree.
- **Agents:** Claim Reader, Difference Finder, Experiment Designer, Runner and Statistician.
- **AI skills shown:** agentic coding, sandboxes, experiment tracking and statistics.
- **Website:** a courtroom view with both sides, the evidence and the final result.
- **Plugin:** give Claude two arXiv links and ask who is right.
- **Test:** use disagreements that later papers have already settled.
- **Hardest part:** cost. Each test gets a fixed limit, and “too expensive to settle” is a valid answer.

### Advanced engineering

- **Differences only:** agents receive a table of what differs between the papers, not both full papers each time.
- **Small tests first:** run many cheap experiments on little data, drop the weak ones, and spend more only on the promising ones.
- **Stop early:** end a test as soon as the statistics are clear enough.
- **Reuse of results:** the same code, data and settings never run twice.
- **Budget manager:** the user sets a limit. An agent chooses the next experiment by expected learning for its cost.
- **Safe sandbox:** generated code runs without internet access, with time and memory limits.
- **Several AIs:** one writes the test, another reviews it, and plain statistics decide the result.
- **Main measurement:** disagreements settled correctly within a fixed budget.

## Project 6: What-If Machine

Change one thing about a past event and watch the possible results branch out, each with a probability and a track record.

- **Users:** students, game designers, planners and product teams.
- **What is different:** MiroFish is already very popular for simulating crowds, so copying it would fail. This one focuses on **being checked**: every simulation type shows how often it was right before.
- **How it works:** builds the event from sources, changes one fact, runs many versions and groups the results.
- **Agents:** Archivist, one agent per main actor, Rule Keeper, Sceptic and Scorer.
- **AI skills shown:** multi-agent simulation, probability scoring and calibration.
- **Website:** a branching tree of futures you can explore.
- **Plugin:** ask Claude, “What if our launch slipped by a month?”
- **Test:** predict events that happened after the model’s training ended, and compare with a simple guess.
- **Safety rule:** no invented quotes from real people, and no election predictions.

### Advanced engineering

- **Mixed cast:** a few key actors use a strong AI. Minor actors use small models or simple rules.
- **Changes only:** each turn sends what changed in the world, not the full history.
- **Memory by role:** an actor sees only what it could have known at that time. This saves tokens and stops it seeing the future.
- **Branch merging:** futures that become nearly the same are joined, so they are not simulated twice.
- **Run until stable:** stop when more simulations no longer change the probabilities.
- **Replay:** every run saves its settings and random seed, so any result can be repeated.
- **Main measurement:** forecast accuracy for each unit of money spent, compared with one strong AI answering directly.

## Project 7: Agent Evolution Lab (parked)

Give it a task, and teams of AI agents compete, combine and improve over several rounds.

- **Users:** developers building AI agents.
- **What is different:** EvoAgentX and similar tools already evolve agents in code. This one is visual, and shows which change made each team better.
- **AI skills shown:** LangGraph, evals, cost control and evolutionary search.
- **Best use:** run it on the first six projects to improve their agents, and publish the gains.
- **Test:** compare the winning team with a hand-made one on tasks neither has seen.
- **Build last:** it needs the tests from the other projects to be useful.

## How the agents will build it

One lead agent holds the plan and splits the work. Each builder owns separate folders, so they do not overwrite each other.

| Agent | Builds | Hands over |
| --- | --- | --- |
| Lead | Shared rules, data formats and reviews | An approved plan for each stage |
| Data | Paper, patent and trend loaders | A filled database |
| Engine | LangGraph agents and search | A tested question-to-answer flow |
| Backend | API, accounts, queue and alerts | A documented API |
| Website | Interactive site and phone app | A working interface |
| Plugin | MCP server, Claude plugin and skill | One-command install |
| Checker | Tests, accuracy and security | A pass or fail with reasons |

### Stages for project 1

1. **Thin slice:** one idea goes from question to sourced answer using a small saved dataset.
2. **Real data:** connect live papers and patents.
3. **Full agents:** add Founder Mode, the Critic, wake-up conditions and accuracy tests.
4. **Interface:** the interactive website, then the phone app.
5. **Plugin and skill:** install and test in both Claude Code and Antigravity.
6. **Launch:** hosting, documentation, demo video and public accuracy page.

A stage starts only after the Checker passes the one before it. The same six stages repeat for each later project.

## Risks and what is needed

### Main risks

- **Seven unfinished projects help less than two finished ones.** Launch project 1 with real users before starting project 2.
- **Made-up evidence.** Any claim without a matching source is removed automatically.
- **AI bills.** Each question gets a spending limit, saved results are reused, and users can bring their own key.
- **Similar projects.** Repeat the search for copies before each new build.
- **You will be asked about the code.** Keep a short note on why each main choice was made, so you can explain it in interviews.

### Needed before live data and launch

- [ ] Final name for project 1
- [ ] Empty public GitHub repository
- [ ] Free OpenAlex key
- [ ] Free USPTO.gov account for patent files
- [ ] One AI provider key
- [ ] Hosting account for the website and database
- [ ] Portfolio link, to match the interactive style

Keys go in a private settings file on your own computer or hosting account, never in chat or on GitHub. The first stage can start without any of these.
