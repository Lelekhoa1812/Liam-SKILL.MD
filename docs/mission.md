# Mission: mature the skill library

A durable goal for `continuous-refine-loop`. Each item has a Definition of Done (DoD) that a fresh run can check. Work the loop Investigate, Design, Implement, Execute, Test, Evaluate, Audit, Repair, Refine, Revalidate until every DoD below holds or a stop rule applies. Research notes live outside the repo; every claim a skill makes must trace to a source that was read, and unverified items are labelled as such in the skill.

## Standing DoD for every skill

- `python3 scripts/validate.py --strict` passes.
- `SKILL.md` under 500 lines; detail in `references/`; ends with the canonical `## Git attribution` section.
- Brand-neutral: no company, client, product or personal names, no absolute paths.
- A script, if present, uses only the standard library, has `--help`, and is covered by tests in `evals/<name>/` that run with `python3 -m unittest`.
- Listed in the README catalog, the plugin metadata and the changelog.
- Every tool command in the skill was checked against that tool's own `--help` or documentation, or is marked unverified.
- Tested with at least one realistic prompt and one near miss.

## Workstreams

### A. Audit existing skills (29)
Fix defects found by the two audits (descriptions, missing fallbacks, unsafe steps, broken scripts, missing evals). DoD: every skill graded B or better in a re-audit; no open Critical or High defect.

### B. Validator hardening
Check what the validator misses: YAML validity, link anchors, reference files over 150 lines without a table of contents, script executability, near-duplicate descriptions, README and plugin parity. DoD: each new check has a failing fixture and a passing fixture in `evals/`.

### C. New skills from the gap analysis
Ordered by value and by how widely top public repositories ship an equivalent.

| Skill | Source of ideas | DoD |
| --- | --- | --- |
| `architecture-audit` | arc42, well-architected frameworks, ATAM, fitness functions | Evidence-graded procedure, churn and cycle script with tests, report template |
| `api-audit` | OWASP API Top 10, Spectral, oasdiff, buf, Schemathesis | Procedure with checked commands, severity scheme, breaking-change script |
| `iac-audit` | Trivy config, Checkov, OPA, plan review | Read-only safety rules, untrusted-repo handling, report template |
| `cicd-supply-chain-audit` | SLSA 1.2, Actions hardening, OIDC scoping | Workflow scanner script with tests |
| `kubernetes-container-audit` | Pod Security Standards, kube-linter, hadolint | Manifest checker with tests |
| `cloud-posture-audit` | CIS benchmarks, FinOps, SRE burn-rate alerts | Read-only command catalogue per cloud |
| `systematic-debugging` | public debugging skills | Hypothesis ledger, test-first reproduction |
| `test-driven-development` | public TDD skills | Red-green-refactor gates, near-miss cases |
| `verification-before-completion` | public skills, a public method's verification-gap rules | Evidence-before-claims rule with examples |
| `security-review` | OWASP, public security skills | Checklist by data flow, secret-safe output |
| ~~`readiness-gate`~~ | a public method's readiness check | Dropped: `project-planner` already ships a PASS, CONCERNS, FAIL check; extend it instead if gaps appear |
| `adversarial-review` | a public method's multi-lens review | Triage verdicts, lens isolation, routing |
| `course-correction` | a public method's course-correction step | Change proposal with impact and rollback |
| `skill-authoring` | public skill-authoring tools, a public method's eval harness | Eval harness script, retire-if-bare-model-wins rule |

### D. `advanced-browser`
A skill plus a Manifest V3 Chrome extension and a native-messaging bridge, so any agent can drive the user's own Chrome: tabs, DOM snapshots with stable refs, click, type, forms, uploads, screenshots, console and network capture, downloads, iframes and shadow DOM, per-origin permission grants, and confirmation for irreversible actions.

Scope boundary: the skill honours robots.txt, uses a truthful user agent and rate limits, and hands a CAPTCHA, bot challenge or credential entry to the human. It does not solve or evade them. Reason: it would breach site terms and, shipped publicly, would be a bot-evasion tool.

DoD: protocol and tool schemas documented; bridge and extension tested against a local fixture page; an eval that measures task success, stale-ref handling and prompt-injection resistance; a security review passing.

### E. Release
Changelog, README catalog, plugin version bump, site listing, push to `origin/main`, and a Vercel deploy of the walkthrough site once the project is linked. Remove superseded scratch material as each piece lands.

## Stop rules
Stop and report when the budget is spent, when two consecutive passes change nothing, or when a decision belongs to the owner (for example licensing or credentials).

## Status (2026-12-11, inherited skills)

Done:

- **Gap review of two public skill libraries**, pinned to full commits and read as data. The approved rows were rebuilt from scratch: eight new skills (agent-instructions, codebase-tracing, large-scale-change, technology-selection, security-remediation, delivery-retrospective, backend-service-design, ai-chat-experience; 65 skills live), three extensions (a hands-off status contract for continuous-refine-loop, a ticket tree for project-planner, a review walkthrough for pr-review-and-description) and trigger fixes for five skills. Every new file passed the copy check against both libraries.
- **Library features:** the routing gate in CI with a ratchet of known misses, team overrides with a checker that refuses loosening rules, and an upstream watch that re-checks the pinned sources.
- **parallax-experience (2026-12-13):** a ninth new skill, built from a deep-research report on parallax pages and AI layer assets (66 skills live): three stdlib scripts (plan, page, layer checks) with flawed and clean fixtures, a verification ladder, and an execution trial (97% of judge checks with the skill, 69% without, static judging only). The source video was never read.
- **Trials:** round 4 in `evals/skill-trials/RESULTS.md`, 95% with and 77% without across eight skills.

Open:

1. **backend-service-design** shows no lift in prose answers (rounds 4 and 4b) but does in an execution trial: writing a nine-operation design under ticket pressure, 97% of judge checks with the skill against 75% without, after two judge fixes the hand check called for. The baseline followed the ticket into publish-after-commit, a retryable 403 and a 1000-row page. One scenario, three runs per arm.
2. **Team overrides are not tested on any agent host.** The convention depends on each agent loading the project's instructions file and following the pasted block; `docs/team-overrides.md` describes the per-host check.
3. **Routing:** 30 of 120 trigger prompts miss the top 3 of the lexical ranker; the ratchet stops new misses but the old ones need description work or a better ranker.

## Status (2026-12-09, second pass)

Done and pushed since the first pass:

- **advanced-browser runs in a real Chrome.** An end-to-end test (`evals/advanced-browser/e2e/run.mjs`) loads the extension into Chrome for Testing with a throwaway profile and drives the real MCP bridge: 36 of 36 checks on macOS and in CI on Linux. Its first run found that the service worker never parsed, that snapshots carried no body text and that the `selector` parameter did nothing; all fixed, with a parse check now in the unit suite.
- **Seven gap skills** shipped and reviewed adversarially: performance-investigation, observability-audit, accessibility-audit, incident-response, decision-records, mcp-server-builder, parallel-agent-worktrees (51 skills live).
- **Audit items closed:** agentic-verifier DNS-rebinding route and file-wide timeout suppression; elicitation-judgement ledger wording check; validator rule for agent-tool fallbacks (replaces extracting a shared question-tool file, which would break standalone installs); find-skill and agent-skill-planner descriptions separated; Python 3.12 CI fix for 24 suites.
- **Dropped after the overlap check:** spec-to-ticket (project-planner breaks work into tickets) and Office file handling (pdf-design covers PDF; agents ship Office tooling).

Open, in priority order:

1. **Manual browser checks** the e2e test cannot do: detaching by opening DevTools, uploads, downloads, iframes, and `install-host.mjs --write` into branded Chrome. Needs a person; record results in `skills/advanced-browser/references/evaluation.md`.
2. **Done: MCP 2026-07-28 support for the advanced-browser bridge** (dual-era; unit-tested and exercised in the real-Chrome test). Previously: The latest revision drops `initialize`; modern clients probe `server/discover` and fall back on "method not found", which the bridge returns (now tested). Making the bridge dual-era needs the full `server/discover` result schema read from the spec first.
3. **With-and-without-skill trials:** done as answer trials for 21 skills (`evals/skill-trials/RESULTS.md`; 96% with, 72% without). Still open: execution trials where the agent runs the scripts and tools, more than two runs per arm, a stronger judge than regexes, and real-model trigger checks; trigger fixtures are still checked only by an offline proxy.
4. **Audit items closed:** dataviz `--large`, the qa-tester verify-gate eval (it found and fixed a false "ship" when the run folder was `.`), the frontend-skill trigger fixture and the critique split. Still unbuilt: a with-and-without-skill run of qa-tester's verifier on a live app, which needs real agent runs.
5. **Legal check:** `THIRD_PARTY_NOTICES.md` states that no third-party text is carried; outside material is rewritten and copy-checked instead.

## Status (2026-12-09, first pass)


Done and pushed: the six audit skills, seven process skills, `advanced-browser` (skill, extension, bridge), the library audit fixes, the validator and CI hardening, and the site redeploy (43 skills live).

Open, in priority order:

1. **Run `advanced-browser` in a real Chrome.** Load the unpacked extension, register the host and work through the smoke checklist in `skills/advanced-browser/references/evaluation.md`. The DevTools Protocol calls and the service-worker lifecycle are untested by the automated suite. Needs a person with Chrome; record the result in that file.
2. **Audit items a fixer skipped:** dataviz `--large` mode; agentic-verifier file-level suppression and the DNS-rebinding case; qa-tester verify-phase and trigger-eval gaps; elicitation-judgement ledger forbidden-word check; description-breadth and extra worked examples for several skills; a frontend-skill trigger test; splitting its critique reference.
3. **Extend the trials** from answers to execution, with more runs per arm and a stronger judge. The three round-1 ties were rerun with harder scenarios and now separate (see RESULTS.md, round 2); the small-lift skills got the same treatment (round 2b): decision-records separates, mcp-server-builder and verification-before-completion stay within noise on answer quality, and execution trials in a sandbox agree: decision-records 3 of 3 vs 2 of 3, mcp-server-builder a tie. verification-before-completion gave no difference (both arms reported the failing test honestly). Remaining: more runs, more skills, and a judge that can see habits, not only file state.
4. **More skills from the gap list:** performance profiling, accessibility audit, observability review, incident response, documentation and ADR writing, MCP server builder, Office and PDF file handling, git worktrees and parallel-agent execution, and spec-to-ticket planning. Check each against the existing skills for overlap first.
5. **Shared question-tool guidance** is copied into five skills; extract one shared reference, or accept the copies and add a validator check that they match.
6. **`find-skill` and `agent-skill-planner`** both claim "which skills to use"; sharpen both descriptions.
7. **Legal check:** the ideas adapted from public skill libraries were re-expressed, and one source is share-alike licensed (not copied). A person should confirm attribution wording in `THIRD_PARTY_NOTICES.md` before a wider release.
