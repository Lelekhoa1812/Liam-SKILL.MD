# Liam-SKILL.MD

**A portable library of skills for AI coding agents.** One folder format that works in Claude Code, Codex, Cursor and OpenCode, with engineering discipline, safe operations workflows and discovery tooling you can drop into any project.

[![validate](https://github.com/Lelekhoa1812/Liam-SKILL.MD/actions/workflows/validate.yml/badge.svg)](https://github.com/Lelekhoa1812/Liam-SKILL.MD/actions/workflows/validate.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Skills](https://img.shields.io/badge/skills-57-informational.svg)](#skill-catalog)
[![Agents](https://img.shields.io/badge/agents-Claude%20Code%20%7C%20Codex%20%7C%20Cursor%20%7C%20OpenCode-informational.svg)](docs/compatibility.md)

[Live Walkthrough](https://skills-walkthrough-pearl.vercel.app/) · Built and owned by [Liam Le](https://my-profile-lelekhoa1812s-projects.vercel.app) ([contact](https://my-profile-lelekhoa1812s-projects.vercel.app/#contact))

---

## Contents

- [Why this exists](#why-this-exists)
- [Skill catalog](#skill-catalog)
- [Quick start](#quick-start)
- [How skills trigger](#how-skills-trigger)
- [Compatibility](#compatibility)
- [Design principles](#design-principles)
- [No agent attribution in git](#no-agent-attribution-in-git)
- [Repository layout](#repository-layout)
- [Quality gates](#quality-gates)
- [Contributing](#contributing)
- [Security](#security)
- [License](#license)

## Why this exists

Coding agents are capable but inconsistent. They over-engineer, ask decisions in chat text, poll terminals in tight loops, clean up other people's uncommitted work, sign commits with their own name, and forget everything when a session ends. Each of those is a habit you can correct once, in writing, instead of every session.

Each skill in this repository captures one such habit as a short, tested instruction set. They are:

- **Portable.** Plain `SKILL.md` folders with only the frontmatter every agent understands.
- **Opinionated about safety.** Read-only by default for operations, named staging for git, never force-push, never leak secrets.
- **Free of agent attribution.** Every skill instructs the agent never to add co-author trailers or "generated with" footers.

## Skill catalog

### Engineering discipline

| Skill | What it does | Use it when |
| --- | --- | --- |
| [`lean-engineering`](skills/lean-engineering/SKILL.md) | Climbs a ladder from "do we need this?" to "write the minimum", fixes bugs at the shared root cause, leaves one runnable check | Writing or changing code, or whenever an abstraction or dependency tempts you |
| [`comment-insight`](skills/comment-insight/SKILL.md) | `Motivation vs Logic` comments for features, `Bugs vs Fixes` for bug fixes | Adding a non-trivial feature or fixing a bug |
| [`code-review-fix-discipline`](skills/code-review-fix-discipline/SKILL.md) | At most three review-fix rounds, cluster by root cause, never re-report resolved findings | Reviewing then fixing a batch of changes |
| [`python-module-naming`](skills/python-module-naming/SKILL.md) | One-word module filenames, grouped by directory | Creating or splitting Python modules |
| [`ai-dev-skills`](skills/ai-dev-skills/SKILL.md) | Router for AI feature work: deep scan, planning, invariants, contract-first, evaluation loops, rollout | Planning or building AI and LLM pipelines |
| [`frontend-skill`](skills/frontend-skill/SKILL.md) | Designs, critiques, audits, polishes and animates frontends through named playbooks (critique, audit, polish, animate, onboard and more) with a shared craft floor | Designing, redesigning or reviewing a website, dashboard, app screen, component, form or design system |
| [`bugfix-with-failing-test`](skills/bugfix-with-failing-test/SKILL.md) | Reproduce the bug, write a test that fails for the reported reason, find the root cause, make the smallest fix, then prove it | Fixing any reported bug |
| [`device-cleanup`](skills/device-cleanup/SKILL.md) | Inventories development storage and guides exact-scope, user-confirmed cleanup with race-aware checks and verification | Freeing disk space used by containers and coding assistants |
| [`dependency-upgrade-safety`](skills/dependency-upgrade-safety/SKILL.md) | Upgrade one dependency at a time: read breaking changes, keep the lockfile change isolated, run the project's own checks, plan the rollback | Upgrading a library, a major version, or responding to an advisory |
| [`elicitation-judgement`](skills/elicitation-judgement/SKILL.md) | Pressure-tests a design decision with isolated sub-agents, each owning one hat or point of view (six hats, plus frontline, cost, adversary, maintainer and precedent), two bounded rounds, and a ledger that keeps every disagreement visible; a checker halts on votes, scores and invented consensus | Comparing design options, reviewing a proposal from several angles, or asking for a six-hats review, pre-mortem or devil's advocate pass |
| [`agent-skill-planner`](skills/agent-skill-planner/SKILL.md) | Sends a task to the Agent Skill Planner over A2A and saves a checked plan: which skills to load, the step to load each one, and the gate for every step. Optionally ranks the local skill library first with the Jev model (TypeSafe) and checks the plan against that shortlist | Planning which skills to use for a task, or running `/agent-skill-planner` |
| [`continuous-refine-loop`](skills/continuous-refine-loop/SKILL.md) | Runs a goal loop from any agent through Investigate, Design, Implement, Execute, Test, Evaluate, Audit, Repair, Refine and Revalidate, with a journal that decides when the goal is met | Keeping a goal going until tests, audit and acceptance checks pass, or running a `/goal` loop |
| [`agentic-researcher`](skills/agentic-researcher/SKILL.md) | Runs an autonomous research programme on any topic for hours or days: grills the researcher through the structured question tool, writes a charter, then loops scout, hypothesise, preregister, run, check, red-team, replicate and grade every claim, with a ledger that hash-locks preregistrations, freezes the evaluator, checks numbers against run logs and never stops for a budget | Researching a question in depth with experiments, simulations, proofs or data analysis, reproducing a paper, or running an autonomous research loop under human supervision |
| [`project-planner`](skills/project-planner/SKILL.md) | Turns a rough idea or notes into a checked plan: a brief, numbered requirements, shared design decisions, and epics and stories each with a verify step; a script returns PASS, CONCERNS or FAIL | Planning a feature or initiative, writing requirements, epics or stories, or checking whether a spec is ready to build |
| [`agentic-verifier`](skills/agentic-verifier/SKILL.md) | Checks public sites and APIs for agent readiness, scans agent and LLM code in any language for unbounded loops, missing timeouts, unvalidated output and leaked credentials, and guides building durable agents and gateway routing | Checking agent readiness, reviewing or building an AI agent or tool-calling loop, or setting up model routing and budgets |
| [`pr-review-and-description`](skills/pr-review-and-description/SKILL.md) | Write a pull-request description a reviewer can act on, and review others' PRs in a fixed order: correctness, tests, design, style | Opening, sizing or reviewing a pull request |
| [`release-and-changelog`](skills/release-and-changelog/SKILL.md) | Choose the next version from the diff, write changelog entries a user can act on, and run the pre-tag checklist | Cutting a release, tagging a version, or writing release notes |
| [`qa-tester`](skills/qa-tester/SKILL.md) | Runs a risk-based QA pass with a swarm of observe-only testers across functional, edge-case, web, performance, security and protocol angles, gated by a written authorisation record, with verified findings and an honest report | Testing, a bug hunt, pressure-testing code or a pre-release check, including controlled production checks |
| [`systematic-debugging`](skills/systematic-debugging/SKILL.md) | Finds the root cause of a failure that is not yet a reproduced bug: a reproduction command first, a hypothesis ledger with falsifiers, bisecting, and a stop after three failed fixes | Intermittent or "works on my machine" failures, CI-only failures, or a bug that earlier fixes did not cure |
| [`test-driven-development`](skills/test-driven-development/SKILL.md) | Red-green-refactor in vertical slices: one failing test for one behaviour, proof it fails for the right reason, the minimum code to pass, refactor on green | Building new behaviour test-first; not for a reported bug, which `bugfix-with-failing-test` owns |
| [`verification-before-completion`](skills/verification-before-completion/SKILL.md) | No "done", "fixed" or "passing" without a command run in this session that proves it; an evidence log refuses a verified claim without a recorded run | About to claim completion, or a sub-agent reports success |
| [`security-review`](skills/security-review/SKILL.md) | Reviews application code by data flow from untrusted source to dangerous sink, reports only what is traced with file and line, never prints secrets; a scanner lists candidate sinks | Security review of a diff, pull request or module, including agent code |
| [`security-remediation`](skills/security-remediation/SKILL.md) | Resolves existing findings from a review, pentest, scanner or bounty: triage with evidence, rank by exploitability, fix at the owning boundary, search for siblings, add a regression test and a preventive gate, rotate leaked secrets; a ledger tracks each finding | Fixing a list of security findings, not starting a new scan |
| [`adversarial-review`](skills/adversarial-review/SKILL.md) | Reviews a concrete change through isolated lenses, triages every finding to one verdict, discards reviewers' own severity, routes what is kept | A blind or multi-angle review of a diff, pull request or plan |
| [`course-correction`](skills/course-correction/SKILL.md) | Stops a build when the plan turns out wrong and writes a change proposal with a script-found impact list, options, rollback and what to re-approve | A requirement changes mid-build, an assumption fails, or scope creeps |
| [`skill-authoring`](skills/skill-authoring/SKILL.md) | Creates, lints, tests and retires skills for any agent, with a linter and an offline trigger proxy | Writing or fixing a skill, or asking whether one is worth keeping |
| [`performance-investigation`](skills/performance-investigation/SKILL.md) | Makes a system measurably faster against a numeric budget: repeatable benchmark, baseline spread, profile before changing, one change at a time, and a bootstrap comparison that can gate CI | "Make it faster", "p95 is too high", "is this change actually faster", or a target such as "under 300 ms" |
| [`decision-records`](skills/decision-records/SKILL.md) | Writes and maintains architecture decision records with honest status, options that lost and both-way supersede links; a script creates, lints and indexes the folder | Recording, superseding or checking an ADR or design decision |
| [`mcp-server-builder`](skills/mcp-server-builder/SKILL.md) | Designs, builds and tests an MCP server: transport, few task-shaped tools, error semantics, security rules and protocol versions, with a stdio smoke test | Building, wrapping or fixing an MCP server, or turning an API or CLI into MCP tools |
| [`data-migration`](skills/data-migration/SKILL.md) | Plans and runs schema, stored-data and writer migrations with a five-question cutover table, writer fencing checked at the write, a paused-old-writer rehearsal, expand–migrate–contract backfills and branch-aware migration numbers; scripts check the plan and the numbering | Changing a schema, a stored format or which service writes the data, or planning a backfill or cutover |
| [`ci-pipeline-design`](skills/ci-pipeline-design/SKILL.md) | Designs, speeds up and repairs CI: one always-run aggregate gate, conservative path-based lanes, shard-count checks, no rerun-until-green, bulk-failure triage; scripts pick lanes, summarise JUnit shards and decide the gate | Building or fixing a pipeline, making CI faster, sharding tests or triaging many red jobs |
| [`plain-technical-writing`](skills/plain-technical-writing/SKILL.md) | Edits replies, PR and issue text, commit bodies and docs into short factual prose: mark what must survive, cut, then check nothing was lost; a linter flags filler, hedges, long sentences and dropped facts | Tightening or rewriting technical prose without losing facts or the requested voice |
| [`chrome-extension-builder`](skills/chrome-extension-builder/SKILL.md) | Builds and debugs Manifest V3 extensions: least-privilege permissions, a service worker that survives being stopped, messaging, side panels, store preparation; a manifest linter flags risky or broken settings | Creating, fixing or preparing a browser extension for the Web Store |
| [`stack-diagram`](skills/stack-diagram/SKILL.md) | Turns a described stack into one self-contained, accessible HTML/SVG architecture diagram with groups, three edge kinds and a legend, built from a JSON spec and checked for external loads | Drawing a system, stack or request flow as an architecture diagram |
| [`large-scale-change`](skills/large-scale-change/SKILL.md) | Carries a cross-cutting change (replace an API at hundreds of call sites, swap a framework, port a module) to a done-search that prints nothing, through an inventory, a per-unit ledger, codemods with a reviewed sample, small green batches and a gate that blocks new old-style use | Migrating, renaming or removing something across many files or services |
| [`codebase-tracing`](skills/codebase-tracing/SKILL.md) | Traces one request, job or event end to end through unfamiliar code and writes notes where every claim cites path:line and is marked read, run or inferred; scripts check the anchors and list entry points | Understanding how code works before changing or explaining it, or estimating a change's impact |
| [`technology-selection`](skills/technology-selection/SKILL.md) | Chooses a language, framework, library, database, host or vendor (or build versus buy) from must-haves, weighted criteria and dated primary evidence, keeping the current stack as the baseline, with a spike, exit cost and a sensitivity check | Picking or replacing a technology, or deciding whether to build or buy |
| [`backend-service-design`](skills/backend-service-design/SKILL.md) | Decides, per endpoint, RPC, webhook or consumer: boundary parsing, object-level authorisation, transaction and concurrency control, idempotency and outbox, an RFC 9457 error contract, downstream timeouts and retries, page limits and tests; a checker fails unsafe operation specs | Designing or building a backend operation, before and during coding |
| [`ai-chat-experience`](skills/ai-chat-experience/SKILL.md) | Designs and reviews AI chat and agent interfaces: streaming without jumps, a stop that cancels server work, distinct accessible states, tool-call approvals, citations, branches, feedback and resumable runs; scripts check a states spec and scan for unsafe rendering | Building or reviewing a chat UI, an agent console or a chat-platform bot |
| [`parallax-experience`](skills/parallax-experience/SKILL.md) | Designs, builds and verifies parallax and scroll-driven pages and 2.5D depth from AI-generated layers: brief and scene plan first, native CSS scroll timelines on transform and opacity, a static and reduced-motion fallback, no scroll takeover, layers checked for real transparency, weight and provenance; scripts check the plan, the page and the layers, and a ladder ends in pass, fail or incomplete | Building or repairing a parallax site, scroll story, layered hero or scrubbed media |
| [`delivery-retrospective`](skills/delivery-retrospective/SKILL.md) | Runs an evidence-sourced retrospective of a finished epic or sprint: plan versus shipped from commits, reviews, CI and reverts, last retro's actions first, a few owned and dated actions; scripts measure git history and check the actions | Looking back on finished work, or checking whether last retro's actions happened |

### Audit and challenge

| Skill | What it does | Use it when |
| --- | --- | --- |
| [`architecture-audit`](skills/architecture-audit/SKILL.md) | Challenges each quality attribute with a measurable scenario, checks failure behaviour, cycles, data ownership, bus factor and churn, and grades every finding as executed, documented or asserted; a read-only scanner gathers the evidence | Reviewing or sanity-checking an architecture, a system design or its ADRs |
| [`api-audit`](skills/api-audit/SKILL.md) | Audits REST, GraphQL, gRPC, webhook and event APIs against the OWASP API Top 10 and design standards, with an OpenAPI lint and a breaking-change diff | Reviewing an API, an OpenAPI file or a pull request that changes endpoints |
| [`iac-audit`](skills/iac-audit/SKILL.md) | Read-only scan of Terraform and similar code plus a saved-plan summary of destroys, replacements and IAM changes; never applies | Reviewing infrastructure code or asking whether it is safe to apply |
| [`kubernetes-container-audit`](skills/kubernetes-container-audit/SKILL.md) | Scans manifests and Dockerfiles against the Pod Security Restricted profile and container hygiene, with optional read-only cluster checks | Hardening or reviewing Kubernetes YAML, a Helm chart or a Dockerfile |
| [`cicd-supply-chain-audit`](skills/cicd-supply-chain-audit/SKILL.md) | Scans GitHub Actions workflows for unpinned actions, token permissions, injection and OIDC scope, then reviews provenance and dependency hygiene | Auditing a CI or release pipeline or asking what SLSA level it meets |
| [`cloud-posture-audit`](skills/cloud-posture-audit/SKILL.md) | Audits a live cloud or hosting account through read-only credentials, with a verb guard on every command and an SLO burn-rate calculator | Reviewing cloud security, IAM, cost, backups, alerts or serverless limits |
| [`observability-audit`](skills/observability-audit/SKILL.md) | Reviews SLOs, symptom alerts with runbooks, RED and USE metrics, structured logs and trace propagation, with a scanner for logs that leak secrets, personal data or whole requests | "Can we tell when it breaks", or reviewing monitoring, alerting, logging or tracing |
| [`accessibility-audit`](skills/accessibility-audit/SKILL.md) | Audits a web UI for WCAG 2.2 AA with a static HTML scan, then the keyboard, screen-reader, reflow, contrast and form checks a scan cannot do; every finding names its criterion and evidence | Checking accessibility or WCAG conformance of a page, site or app |
| [`seo-audit`](skills/seo-audit/SKILL.md) | Audits findability in search and AI answers in blocker-first order (crawl, index, canonicals, links, metadata, structured data, answer-ready content), plans URL migrations with one-hop redirects; scripts map the link graph and verify redirects | Checking why pages are not found or indexed, planning a URL migration, or making content answer-ready |

### Browser control

| Skill | What it does | Use it when |
| --- | --- | --- |
| [`advanced-browser`](skills/advanced-browser/SKILL.md) | A Manifest V3 Chrome extension and a dependency-free MCP bridge that let any agent drive the user's own Chrome: snapshots with stable refs, clicks, typing, uploads, console and network, with per-site grants, approval for irreversible actions, human hand-off for CAPTCHAs, sign-ins and payments, and a robots.txt check. It does not solve CAPTCHAs or evade bot detection | Browsing, researching, filling forms or testing a web app in the user's signed-in browser, or setting up browser control for an agent |

### Agent behaviour and collaboration

| Skill | What it does | Use it when |
| --- | --- | --- |
| [`ask-before-deciding`](skills/ask-before-deciding/SKILL.md) | Routes the user's decisions through the structured question tool, batched, recommended option first | Any choice that belongs to the user |
| [`auto-learning`](skills/auto-learning/SKILL.md) | Learns the user's style, conventions and strategic decisions across sessions: capture cheaply, confirm explicit rules, promote on evidence, write only approved diffs, record decisions with supersession | "Remember this", "from now on", repeated corrections, end of a task, auditing what was learned |
| [`scope-signoff`](skills/scope-signoff/SKILL.md) | Builds and revises a client scope and sign-off pack (executive document with confirm tables, online doc copy, wave deck in a house style, cover email) by grilling the conductor in rounds of structured questions until a decision ledger is locked; covers new packs, refreshes, restyles, client-returned v2s and follow-up changes, with a readiness gate and a cross-file consistency checker | Scope document, definition of done, sign-off pack, wave or status deck, trimming a pack for executives, folding in client feedback |
| [`handoff`](skills/handoff/SKILL.md) | Writes a structured `handoff.md` so a fresh session or agent can continue without context rot | Ending a session or passing work on |
| [`concurrent-agent-safety`](skills/concurrent-agent-safety/SKILL.md) | Never revert or clean up other agents' uncommitted work on a shared branch | A dirty tree you did not make; before checkout, restore, reset, clean or stash |
| [`parallel-agent-worktrees`](skills/parallel-agent-worktrees/SKILL.md) | Splits a job across agents that write at the same time, one git worktree and branch each; a planner checks file overlap and dependency order and prints the worktree and merge commands | Fanning work out to several agents or sessions at once |
| [`no-polling-loops`](skills/no-polling-loops/SKILL.md) | Waits instead of hammering the terminal for status | Builds, tests, container starts, slow requests |
| [`git-commit-hygiene`](skills/git-commit-hygiene/SKILL.md) | Named staging, why-and-what messages, no trailers, verify before delivering | Any commit request |
| [`agent-instructions`](skills/agent-instructions/SKILL.md) | Sets up, audits and prunes AGENTS.md, CLAUDE.md and similar files: only rules that change behaviour, commands first, checkable rules turned into tests or hooks, dated pitfalls, one canonical file within a size budget | Writing, reviewing or slimming a repository's agent instruction files |

### Operations and reliability

| Skill | What it does | Use it when |
| --- | --- | --- |
| [`incident-response`](skills/incident-response/SKILL.md) | Runs a live incident: declare, severity, roles, stabilise first, approval for every production change, a UTC timeline with durations and comms gaps, then a blameless postmortem | Production is down or customers are affected, or writing the postmortem |
| [`db-egress`](skills/db-egress/SKILL.md) | Troubleshoots and prevents database network-egress spikes caused by wide rows read in loops; includes patterns, incident playbook, measurement and proof tests | Writing queries, polls or progress writes; investigating a transfer bill |
| [`redeploy-after-rate-limit`](skills/redeploy-after-rate-limit/SKILL.md) | One-time, read-mostly redeploy of the latest main after a hosting platform's deployment limit resets | A deployment was refused with "rate limited, retry later" |
| [`keepalive-ping`](skills/keepalive-ping/SKILL.md) | One read-only request to a readiness endpoint so a free-tier dependency is not paused | Scheduling a heartbeat for an idle service |

### Discovery

| Skill | What it does | Use it when |
| --- | --- | --- |
| [`interview-html`](skills/interview-html/SKILL.md) | Builds client discovery questionnaires as interactive HTML: strategic questions in plain language, coupled with design-standard questions, with an accessible starter file and a PRD hand-off | Gathering requirements, a PRD intake, stakeholder interviews |
| [`pdf-design`](skills/pdf-design/SKILL.md) | Designs top-tier PDFs with an answer-first strategy-paper standard, a token-driven component library and a Chrome render script that checks fonts, text size, footer clearance and margins | Writing an executive paper, board brief, proposal, scorecard or client PDF that must look finished; not for slide decks or spreadsheets |
| [`dataviz`](skills/dataviz/SKILL.md) | Chooses and builds charts, stat tiles and dashboards to an accessible standard: chart selection, palettes with contrast checks, labels, numbers and layout | Any chart, graph, dashboard or data visual in any medium |
| [`find-skill`](skills/find-skill/SKILL.md) | Finds the skills that fit a request and arranges them into an ordered pipeline, with a gate and a hand-off at each stage | Which skill applies, "find a skill", or a multi-step job that needs several skills |

## Quick start

```bash
git clone https://github.com/Lelekhoa1812/Liam-SKILL.MD.git
cd Liam-SKILL.MD
scripts/install.sh --dry-run     # see what would happen
scripts/install.sh               # symlink every skill into ~/.claude/skills and ~/.agents/skills
```

Start a new agent session so it rescans its skills. Update later with `git pull`; symlinks follow.

Useful options:

```bash
scripts/install.sh --skill handoff --skill db-egress    # only some skills
scripts/install.sh --agent cursor --copy                # copy instead of symlink, one agent
scripts/install.sh --scope project                      # install into the current project
scripts/install.sh --uninstall                          # remove what the script installed
```

Prefer manual control? Copy any `skills/<name>/` folder into your agent's skills folder (see [compatibility](docs/compatibility.md)).

## How skills trigger

An agent sees each skill's name and description at start-up and loads the full instructions only when a request matches. Descriptions here name the concrete situations, so you rarely need to call a skill by name. Examples:

| You say | Skill that loads |
| --- | --- |
| "Handoff this session, focus on the failing tests" | `handoff` |
| "Our database transfer bill spiked after the new poller" | `db-egress` |
| "Commit these two files" | `git-commit-hygiene` |
| "I need discovery questions for a client interview as an HTML form" | `interview-html` |
| "Production didn't deploy, the platform said it was rate limited" | `redeploy-after-rate-limit` |

## Claude Code plugin and the skill planner

Install the skills as the `liam-skills` Claude Code plugin. Its skills are namespaced as `liam-skills:<name>` (for example `liam-skills:auto-learning`), so they never collide with similarly named skills from elsewhere.

```bash
claude plugin marketplace add Lelekhoa1812/Liam-SKILL.MD
claude plugin install liam-skills@liam-skills-marketplace
```

The `liam-skills:` prefix is specific to Claude Code. Other agents load the same `skills/` folders under their plain names.

[`tools/agent-skill-planner`](tools/agent-skill-planner/README.md) is an A2A 1.0 agent. Send it a task of up to 200,000 tokens and it returns a step-by-step plan: which skills to load, when to load them, and how to combine them. It plans with NVIDIA NIM agents over this skill library and keeps each session durable in MongoDB.

## Compatibility

| Agent | Project folder | User folder |
| --- | --- | --- |
| Claude Code | `.claude/skills/` | `~/.claude/skills/` |
| Codex | `.agents/skills/` | see [docs](docs/compatibility.md) |
| Cursor | `.cursor/skills/`, `.agents/skills/` | `~/.cursor/skills/`, `~/.agents/skills/` |
| OpenCode | `.opencode/skills/`, `.claude/skills/`, `.agents/skills/` | `~/.config/opencode/skills/`, `~/.claude/skills/`, `~/.agents/skills/` |

Skills never depend on one agent's tools. Where a skill needs a decision it names the tool as an example and gives a plain-chat fallback. Full notes, sources and duplicate-avoidance advice: [docs/compatibility.md](docs/compatibility.md).

## Design principles

1. **Description first.** The description decides whether a skill loads, so it says what the skill does and when to use it, in concrete terms.
2. **Progressive disclosure.** `SKILL.md` stays under 500 lines; detail lives in `references/` and is linked with a line saying when to read it.
3. **Explain why.** Rules carry their reasons so an agent can handle cases the author did not list.
4. **Safe by default.** Operations skills are read-only unless a step says otherwise; git skills stage by name and never force-push; secrets are never written to files or output.
5. **Honest about evidence.** Skills distinguish what was tested from what was not, and say so.

## No agent attribution in git

Every skill ends with the same section instructing the agent never to add `Co-authored-by` trailers, "Generated with" footers or any other agent attribution to commits, pull requests, tags or release notes, whichever agent is running and whatever its defaults are.

It is enforced in three places:

| Layer | How |
| --- | --- |
| Skills | `scripts/validate.py` fails if a skill's last section is not the canonical `## Git attribution` text |
| Local | `.githooks/commit-msg` rejects messages with trailers; enable with `git config core.hooksPath .githooks` |
| CI | the `validate` workflow scans the whole commit history for `Co-authored-by` lines |

If an IDE or wrapper injects a trailer anyway, the [`git-commit-hygiene`](skills/git-commit-hygiene/SKILL.md) skill documents a last-resort plumbing method that produces a clean commit with the repository's configured identity.

## Repository layout

```text
.
├── skills/                     one folder per skill
│   └── <name>/
│       ├── SKILL.md            frontmatter (name, description) + instructions
│       ├── references/         detail loaded on demand
│       └── assets/             templates and files used in output
├── scripts/
│   ├── validate.py             repository checks (also run in CI)
│   └── install.sh              install skills into agent skill folders
├── evals/<name>/               evaluation kits (practice apps, scoring harness); not installed
├── templates/SKILL.md          starting point for a new skill
├── docs/
│   ├── compatibility.md        where each agent looks, and portability rules
│   └── authoring.md            how to write and test a skill
├── .githooks/commit-msg        rejects agent attribution in commit messages
├── .github/                    CI, issue and pull request templates, CODEOWNERS
├── .cursor/rules/              always-on Cursor rule pointing at AGENTS.md
├── AGENTS.md                   instructions for any agent working in this repo
└── CLAUDE.md                   imports AGENTS.md for Claude Code
```

## Quality gates

```bash
python3 scripts/validate.py --strict
```

The validator checks, for every skill: portable frontmatter, `name` equal to the folder, description length, `SKILL.md` size, the final `## Git attribution` section, relative links, and that the skill is listed in this README. Across the repository it rejects secret-shaped strings, absolute home paths and personal email addresses. CI runs it on every push and pull request, lints the shell scripts with ShellCheck, and scans commit history for attribution trailers.

`python3 scripts/run_evals.py` runs every skill's tests. It includes the routing gate (`scripts/routing_check.py`), which ranks each `evals/<skill>/trigger-queries.json` prompt with the find-skill ranker and fails when a prompt stops reaching its skill, or a near miss starts ranking first. Known misses live in `evals/routing/known-misses.json`; after improving a description, run `python3 scripts/routing_check.py --update` so the list only shrinks.

A project can add its own rules to an installed skill without forking it; see [docs/team-overrides.md](docs/team-overrides.md).

## Contributing

Contributions are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) and [docs/authoring.md](docs/authoring.md), then open an issue or pull request. Please follow the [code of conduct](CODE_OF_CONDUCT.md). Changes are recorded in the [changelog](CHANGELOG.md).

## Security

Skills are instructions executed with the user's permissions. Report anything that could cause harm (destructive steps without confirmation, secret exposure, untrusted input overriding the user) privately, as described in [SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE). No third-party text or code is carried; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
