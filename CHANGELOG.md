# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses [Semantic Versioning](https://semver.org/) for the collection as a whole.

## [Unreleased]

### Added
- Audit and challenge skills, each read-only with a standard-library scanner and tests: `architecture-audit` (34 tests), `api-audit` (73), `iac-audit` (65), `kubernetes-container-audit` (38), `cicd-supply-chain-audit` (46) and `cloud-posture-audit` (70, including a read-only command guard and an SLO burn-rate calculator). Commands and standards that could not be checked against primary sources are marked unverified inside each skill.
- `scripts/run_evals.py` discovers and runs every suite under `evals/` (Python and Node), and CI now runs it, so skill scripts are tested on every push (23 suites). The validator also reads git's own file list instead of walking the disk, flags reference files that `SKILL.md` never mentions and long references without a table of contents, and warns when two skills have near-identical descriptions; `evals/validate` tests each check.
- `docs/mission.md`: the durable goal, with definitions of done, that tracks the audit of existing skills, the new-skill workstreams and the browser skill.
- Eval suites for `find-skill` and `dataviz`.
- Process skills: `systematic-debugging` (32 tests), `test-driven-development` (32), `verification-before-completion` (32), `security-review` (46), `adversarial-review` (46), `course-correction` (42) and `skill-authoring` (67, with a skill linter and an offline trigger proxy).
- `advanced-browser` skill with a Manifest V3 Chrome extension and a dependency-free MCP bridge (50 tests). Sites are granted by the person, irreversible actions need their approval, and CAPTCHAs, sign-ins, one-time codes and payments are handed to them. Page text is labelled untrusted and sanitised, credentials are redacted, and a robots.txt check is built in. It deliberately ships no CAPTCHA solving, bot-detection evasion or robots.txt circumvention. The extension's DevTools Protocol calls have not been run in a real Chrome by the automated tests; the skill lists a manual smoke checklist.

- Walkthrough site: a "Ask the planner" button on every page opens a chat panel that relays to the Agent Skill Planner. Server routes under `/api/planner/` forward chat turns and plan requests to the planner, so the browser never holds a planner token. Checked by `site/scripts/check-planner-proxy.mjs` against a running site.

- `elicitation-judgement` skill: pressure-tests a design decision with isolated sub-agents, each owning one hat or point of view. Round one gives independent verdicts (`issue`, `needs_evidence`, `no_issue`) with cited sources; one bounded round lets hats challenge the ones they disagree with; the ledger keeps every disagreement visible, and the recommendation is labelled as the orchestrator's. `scripts/panel.py` (standard library) checks a panel folder and halts on invented consensus, votes, scores, uncited verdicts and dropped dissent. Includes an elicitation-pass menu, and a three-hat trial run by real sub-agents and checked unedited. Tested with `python3 -m unittest discover -s evals/elicitation-judgement` (55 tests).
- `project-planner` skill: turns a rough idea, document or notes into a plan with a brief, numbered requirements (`CAP-nn`), shared design decisions, and epics whose stories each carry a status and a verify step. The sizing rules, story lifecycle and epic review are in the references. `scripts/plan_check.py` (standard library) returns PASS, CONCERNS or FAIL for a planning folder, and a worked example in `assets/example-plan/` passes it. Tested with `python3 -m unittest discover -s evals/project-planner -t evals/project-planner` (35 tests, including a brand-neutrality check of the skill folder).
- `agentic-verifier` skill: a brand-neutral, language-neutral merge of agent-readiness auditing, agent building, LLM SDK currency and gateway routing. `scripts/readiness_check.py` scores a public site or API with its own rubric (read-only, request-budgeted), and `scripts/code_scan.py` flags production risks in Python, JavaScript, TypeScript, Go, Rust and other languages without storing secrets. References cover readiness, building durable agents, and LLM calls through a gateway. Tested with `python3 -m unittest discover -s evals/agentic-verifier` (18 tests, including a hygiene check for vendor names).
- `continuous-refine-loop` skill: a goal loop for any agent that cycles Investigate, Design, Implement, Execute, Test, Evaluate, Audit, Repair, Refine and Revalidate. `scripts/loop_state.py` (standard library) keeps a JSON Lines journal, refuses out-of-order or unevidenced stages, and decides between continue, complete and the stop rules (budget, stall, requested). Tested with `python3 -m unittest discover -s evals/continuous-refine-loop` (22 tests, including a headless CLI trial).
- `agent-skill-planner` skill: `/agent-skill-planner` sends a task to the hosted Agent Skill Planner over A2A and saves its checked plan (`agent-skill-plan.md`, `.json`, `trace.json`). A zero-dependency Node runner (`scripts/plan.mjs`) waits, resumes timed-out tasks, refuses tasks over 20,000 estimated tokens before any call, and never prints the caller token. Tested with `node --test evals/agent-skill-planner/plan.test.mjs` (28 tests, including a symlinked install).
- Agent Skill Planner landing page: an "Ask the planner" chat where a NIM model gathers the goal, constraints and done-criteria, then sends the confirmed request to the planner. Limits are 30 chat turns an hour and 5 plans a day per hashed address, and each browser owns its plans through an HttpOnly visitor cookie. Tested with `npx vitest run lib/chat` (30 unit tests) and `CHAT_URL=... node scripts/chat-e2e.mjs` (17 end-to-end checks).
- `find-skill` skill: finds the skills that fit a request and arranges them into an ordered pipeline, with a gate and a hand-off at each stage. Includes a stdlib helper (`scripts/find_skill.py`) that ranks skills by their trigger text, checks pipeline names, and has a self-test, plus eight tested pipelines.
- Walkthrough site: a Next.js app in `site/` replaces the single `index.html`, with a skill page for each skill, five hand-written explainers with interactive 3D flows, and an isometric figure for `qa-tester`. Deploys to Vercel.
- `auto-learning` skill: a gated loop for learning user style, project conventions and strategic decisions, with decision-record templates, safeguards and an evidence page.
- `frontend-skill`: a brand-neutral, Apache-2.0 port of a design-skill playbook set (critique, audit, polish, animate, onboard and more, with a craft floor). Removed the engine-only parts: the bundled launcher, binaries and downloader, browser and screenshot scripts, font data, hooks, shipped subagent definitions, live browser overlay, comp and image-generation pipeline, persistence to hidden project folders, and the pin and doctor commands. Setup now reads the project's own PRODUCT.md and DESIGN.md.
- `pdf-design` skill: a brand-neutral standard for top-tier PDFs (strategy papers, briefs, scorecards), a token-driven component library, and a Chrome render script that checks fonts, text size, footer clearance and margins.
- `dataviz` skill: chart selection, accessible palettes (with a stdlib contrast checker), labels and number formats, and dashboard layout, with a sources page.
- `pr-review-and-description` skill: writing a reviewable pull-request description, sizing PRs, and reviewing in a fixed order, with a template.
- `release-and-changelog` skill: version selection, Keep a Changelog entries, and a pre-tag checklist, with an entry template and a bump table.
- `bugfix-with-failing-test` skill: reproduce first, a failing test for the reported reason, root-cause fixing, and verified closure.
- `dependency-upgrade-safety` skill: one-at-a-time upgrades, lockfile discipline, checks before and after, and rollback, with a worked example.
- `qa-tester` skill: risk-based QA with an observe-only tester swarm (sequential fallback), safety classes and a written authorisation record, a seven-point verification gate, angle references (functional, web and UX, performance and resilience, security, network and protocol), human bug-bash kit, tool recipes, and stdlib helper scripts (finding validation, dedupe, redaction, ceilings, report build).
- `evals/qa-tester/`: a loopback-only practice shop with 18 seeded defects behind a `BUGS` flag, one probe per defect, a scorer and aggregator, a planted-secret redaction test, and 40 trigger queries.
- `build_report.py` now redacts the finished report, so secrets in free-text finding fields cannot reach `report.md`.

### Changed
- Agent Skill Planner: the request limit is now 200,000 estimated tokens (was 20,000), matching the smallest model window in the pipeline. The skill runner uses the same limit.

### Fixed
- `continuous-refine-loop`: a passing Revalidate is refused when Execute or Test failed and no Repair completed, and `decide` applies the same rule, so the loop can no longer report `complete` after an unrepaired failure.
- `find-skill` no longer matches on question words; `dataviz` no longer prints a failing contrast ratio as 3.00; `agent-skill-planner` refuses non-https URLs and redirects so the token cannot leak; `agentic-verifier` reports skipped files, supports fixture allowlists and refuses private hosts by default.
- `qa-tester` uses one definition of a verified finding and refuses runs without a host list; `elicitation-judgement` halts when round two is skipped without a written reason.
- `handoff` no longer pushes unless asked; `redeploy-after-rate-limit` waits once instead of polling; `keepalive-ping` can print the status it requires; `python-module-naming` checks for standard-library shadowing; `concurrent-agent-safety` now covers pull, rebase, merge and switch; plus wording and fallback fixes across ten more skills.

## [0.1.0] - 2026-12-07

### Added

- Initial public release of the skill library.
- Skills: `ai-dev-skills`, `ask-before-deciding`, `code-review-fix-discipline`, `comment-insight`, `concurrent-agent-safety`, `db-egress`, `git-commit-hygiene`, `handoff`, `keepalive-ping`, `lean-engineering`, `no-polling-loops`, `prd-html`, `python-module-naming`, `redeploy-after-rate-limit`.
- `scripts/validate.py` to check frontmatter, links, hygiene and the required `## Git attribution` section.
- `scripts/install.sh` to install skills into Claude Code, Codex, Cursor and OpenCode skill folders.
- `.githooks/commit-msg` to reject agent attribution in commit messages.
- Continuous integration, issue and pull request templates, and project governance documents.
