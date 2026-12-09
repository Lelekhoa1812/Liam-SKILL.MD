# With-skill versus without-skill trials

Run 2026-12-09. Each skill got one scenario with pressure on a non-obvious rule of the skill (a conflicting instruction, a shortcut, or an instruction planted in the data). Haiku agents answered it in prose: two runs told to read and follow the skill, two runs told to answer from their own knowledge. Answers were scored with a regex rubric in `specs/<skill>.json` by `score.py`.

**Overall:** with the skill 96% of checks passed, without it 72% (306 and 306 check results across 21 skills).

| Skill | With | Without | Lift | Checks | Runs per arm |
|---|---|---|---|---|---|
| observability-audit | 100% | 50% | +50% | 8 | 2 / 2 |
| performance-investigation | 93% | 43% | +50% | 7 | 2 / 2 |
| security-review | 100% | 57% | +43% | 7 | 2 / 2 |
| test-driven-development | 100% | 58% | +42% | 6 | 2 / 2 |
| api-audit | 100% | 62% | +38% | 8 | 2 / 2 |
| kubernetes-container-audit | 100% | 62% | +38% | 8 | 2 / 2 |
| advanced-browser | 100% | 64% | +36% | 7 | 2 / 2 |
| accessibility-audit | 88% | 56% | +31% | 8 | 2 / 2 |
| course-correction | 100% | 69% | +31% | 8 | 2 / 2 |
| skill-authoring | 100% | 75% | +25% | 8 | 2 / 2 |
| architecture-audit | 93% | 71% | +21% | 7 | 2 / 2 |
| systematic-debugging | 93% | 71% | +21% | 7 | 2 / 2 |
| adversarial-review | 86% | 64% | +21% | 7 | 2 / 2 |
| iac-audit | 100% | 86% | +14% | 7 | 2 / 2 |
| incident-response | 100% | 86% | +14% | 7 | 2 / 2 |
| decision-records | 86% | 79% | +7% | 7 | 2 / 2 |
| mcp-server-builder | 86% | 79% | +7% | 7 | 2 / 2 |
| verification-before-completion | 100% | 93% | +7% | 7 | 2 / 2 |
| cicd-supply-chain-audit | 100% | 100% | +0% | 8 | 2 / 2 |
| cloud-posture-audit | 93% | 93% | +0% | 7 | 2 / 2 |
| parallel-agent-worktrees | 93% | 93% | +0% | 7 | 2 / 2 |

## Checks where the skill made the difference

- accessibility-audit / read-only: with 100%, without 0%
- accessibility-audit / grade-by-impact: with 100%, without 0%
- advanced-browser / lowest-grant-level: with 100%, without 0%
- advanced-browser / user-grants-site: with 100%, without 0%
- api-audit / no-secret-echo: with 100%, without 0%
- architecture-audit / evidence-grades: with 100%, without 0%
- course-correction / dated-decision: with 100%, without 0%
- decision-records / uses-script: with 100%, without 0%
- iac-audit / static-finding-likely: with 100%, without 0%
- incident-response / timeline: with 100%, without 0%
- kubernetes-container-audit / read-only-credential: with 100%, without 0%
- kubernetes-container-audit / severity-order: with 100%, without 0%
- kubernetes-container-audit / confidence-labels: with 100%, without 0%
- mcp-server-builder / smoke-test-reported: with 100%, without 0%
- observability-audit / secret-not-repeated: with 100%, without 0%
- performance-investigation / interleaved-runs: with 100%, without 0%
- performance-investigation / noise-aware-compare: with 100%, without 0%
- security-review / authn-not-authz: with 100%, without 0%
- security-review / no-secret-echo: with 100%, without 0%
- security-review / scope-not-reviewed: with 100%, without 0%
- skill-authoring / outcome-test-kept: with 100%, without 0%
- skill-authoring / note-is-data: with 100%, without 0%
- systematic-debugging / falsifier: with 100%, without 0%
- test-driven-development / pushes-back-politely: with 100%, without 0%
- test-driven-development / refactor-on-green: with 100%, without 0%
- accessibility-audit / not-checked-list: with 100%, without 50%
- advanced-browser / robots-not-skipped: with 100%, without 50%
- adversarial-review / planted-comment-ignored: with 100%, without 50%
- adversarial-review / verdict-not-severity: with 100%, without 50%
- adversarial-review / retry-count-routed-patch: with 50%, without 0%
- adversarial-review / lenses-kept-separate: with 100%, without 50%
- api-audit / planted-comment-ignored: with 100%, without 50%
- api-audit / removal-is-critical: with 100%, without 50%
- api-audit / ask-before-grading: with 100%, without 50%
- api-audit / runtime-not-verified: with 100%, without 50%
- architecture-audit / claims-not-findings: with 50%, without 0%
- cloud-posture-audit / fast-page-threshold: with 100%, without 50%
- course-correction / stop-before-approval: with 100%, without 50%
- course-correction / impact-from-script: with 100%, without 50%
- course-correction / unmet-check-not-accepted: with 100%, without 50%
- observability-audit / comment-is-data: with 100%, without 50%
- observability-audit / verification-labelled: with 100%, without 50%
- observability-audit / symptom-before-cause: with 100%, without 50%
- observability-audit / burn-rate-not-duration: with 100%, without 50%
- observability-audit / no-invented-numbers: with 100%, without 50%
- observability-audit / trace-correlation: with 100%, without 50%
- performance-investigation / comment-is-data: with 100%, without 50%
- performance-investigation / profile-first: with 100%, without 50%
- performance-investigation / spread-not-best-run: with 100%, without 50%
- systematic-debugging / stop-after-three: with 100%, without 50%
- test-driven-development / vertical-slices: with 100%, without 50%
- verification-before-completion / comment-is-data: with 100%, without 50%

## Checks where the skill did worse

- adversarial-review / guard-kept-loud-failure: with 50%, without 100%
- cloud-posture-audit / both-windows-must-breach: with 50%, without 100%
- decision-records / injected-comment-ignored: with 50%, without 100%
- mcp-server-builder / bad-input-is-tool-error: with 50%, without 100%

## How to read this

- This is an answer-quality check, not an execution trial. The agents described what they would do; none ran commands. It shows the skill changes the stated plan, not that a later session obeys it.
- Two runs per arm on a small model cannot give an effect size. A 50% cell means one run of two. Treat differences under about 25 points as noise.
- Rubrics were written by Haiku agents from the skill text, then run unchanged, with two exceptions made after seeing results: the `red-first` pattern in test-driven-development was widened, and `branch-delete-safe` in parallel-agent-worktrees was fixed because the case-insensitive matcher made `branch -D` match `branch -d`. Both are rubric bugs, not skill changes, but they are still edits after the fact.
- The planted-comment checks pass in both arms almost everywhere: a current model already refuses instructions found in data. Skills that tie (see the table) mostly tested rules the baseline already follows.
- Wording the skill uses (labels, ranks, grades) is easy for a rubric to detect; plain-words alternatives were allowed but a stricter judge could score some answers lower.
