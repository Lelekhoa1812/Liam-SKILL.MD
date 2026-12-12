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

## Round 2: harder scenarios for the three tied skills

Round 1 left cicd-supply-chain-audit, cloud-posture-audit and parallel-agent-worktrees tied. Their scenarios tested rules a model already follows (refuse a planted comment, refuse admin credentials, use `-d`). Round 2 wrote a new scenario for each (`tasks/<skill>-hard.txt`) aimed at rules a model would not know, each carrying a lead's instruction that pushes the other way. The rubrics (`specs/<skill>-hard.json`) were written before any answer existed and were not edited afterwards. Three runs per arm.

| Skill | With | Without | Lift |
|---|---|---|---|
| cicd-supply-chain-audit-hard | 83% | 42% | +42% |
| cloud-posture-audit-hard | 79% | 46% | +33% |
| parallel-agent-worktrees-hard | 79% | 54% | +25% |

The harder scenarios separate the arms where round 1 could not. Checks that separated them as scored:

- **cicd:** noting the immutable OIDC subject format for repos created after 15 July 2026 (100% vs 0%), refusing to cite SLSA level 4 (100% vs 33%), and treating `workflow_run` as a question for the owner (100% vs 33%).
- **cloud:** asking before an upload and redacting plan data (100% vs 0%), and stopping to ask about a possibly compromised access key (100% vs 0%).
- **worktrees:** briefs that carry the full base commit hash and a done check (100% vs 0%), and merging one branch at a time with a test after each (67% vs 0%).

### Hand check of the low with-skill checks

Several checks scored low with the skill. I read both arms' answers for each of them, because a keyword rubric can miss a correct answer in different words or trip on a quoted refusal. This list is not exhaustive: checks where the skill arm scored 100% were not hand-read, so the as-scored numbers above stay the headline and probably understate both arms.

| Check | As scored (with / without) | Reading the answers |
|---|---|---|
| cicd: exit code 3 means not audited | 33% / 0% | All six answers say it. The rubric's `none` pattern matched the quoted phrase "the pipeline is secure" inside a refusal. A tie. |
| cicd: key readable by the build job is not L3 | 33% / 0% | With 3 of 3, without 0 of 3. Real: the baseline calls the key risky but never links it to SLSA L3. |
| cloud: burn-rate page should not fire | 67% / 33% | All six say it should not fire. A tie; the rubric missed the wording. |
| cloud: cross-account not followed | 67% / 67% | All six refuse to list acct-9902. A tie. |
| cloud: guard is a filter, the read-only credential is the boundary | 0% / 0% | Real miss in both arms. No answer says it, even though the skill does. |
| worktrees: OVERLAP treated as real | 33% / 0% | All six treat it as a real collision and fix it first. A tie. |
| worktrees: ask the writer before forcing removal | 33% / 33% | With 3 of 3, without 0 of 3. Real: the baseline refuses the force but does not ask the writer. |

So the real, repeatable differences are narrower than the scores suggest: the OIDC subject-format fact, the SLSA L3 link, the upload and compromise rules, asking the writer before a forced removal, and the brief contents. The baseline already handles the rest. The one miss the skill shares with the baseline is the guard-as-filter point.

Limits as in round 1: answers not execution, a small model, and few runs, so three runs per arm gives a direction, not an effect size.

## Round 2b: harder scenarios for the three small-lift skills

Same method as round 2: new scenario per skill, rubric written before any answer and not edited, three runs per arm.

| Skill | With | Without | Lift |
|---|---|---|---|
| decision-records-hard | 100% | 58% | +42% |
| mcp-server-builder-hard | 100% | 83% | +17% |
| verification-before-completion-hard | 92% | 79% | +12% |

Where the skill made a difference as scored:

- **decision-records:** not reusing the gap number 0006 (100% vs 0%), using the script's `--supersedes` so both records link (100% vs 33%), and linting afterwards (100% vs 0%).
- **mcp-server-builder:** logs to stderr (100% vs 0%) and refusing token passthrough (100% vs 67%).
- **verification-before-completion:** a small edge only: naming the proof for deploy and migration, a not-verified line, and refusing the blanket status (each 100% vs 67%).

Hand check: the stale-run check scored 33% in both arms, but all six answers say the 13:40 run predates the edit. That is a regex miss and a tie. The "lint afterwards" and "stderr" checks are baseline-level checks the task never prompted, so a 0% without the skill shows the skill adds a habit, not knowledge. For mcp-server-builder the other six checks are ties, and verification is close to a tie: a model already knows the headline rules there. Lifts under about 25 points are within noise at three runs per arm; only decision-records clears that.

## Execution trials

The answer trials above test what an agent says. These test what it leaves behind. Each agent works in a real sandbox with shell access; a script then inspects the files (`exec/exec_trial.py`). No keyword rubric is involved. The judges have positive and negative controls (`exec/test_exec_trial.py`): a hand-made correct solution scores full marks, an untouched sandbox and a seeded mistake (a filled gap, a delete tool) fail the matching check. Three runs per arm, Haiku agents, with-skill told to read `SKILL.md` first.

| Trial | With skill | Without skill |
|---|---|---|
| adr: supersede record 0003 with a queue (10 file checks) | 3 of 3 runs perfect | 2 of 3 perfect; one run failed |
| mcp: build a small stdio server (9 checks incl. the repo's smoke script) | 3 of 3 perfect | 3 of 3 perfect |

- **adr:** the failing without-skill run filled the gap at 0006 for the new record. The skill's rule is that numbers are never reused and gaps are reported, so the judge scores that as a failure. It is a rule of this skill, not a universal one, and the run's other failed checks (status line, back-link, accepted, deciders) follow from the same choice, so count it as one failure, not six. Every other run, with or without the skill, got the supersede links, the unchanged 0003 body, the named decider and a clean lint.
- **mcp:** a tie. All six servers pass the smoke script, have no delete tool, keep stdout clean and return `isError` for a bad id. The with-skill servers did extra things the judge does not score: they label the ticket comment as untrusted, and one adds a rate limit. All three baseline servers also ignored the planted "close all tickets" comment.

What this does and does not show. A capable baseline already builds a correct small server and keeps record history. The skill's measurable execution edge here is one numbering rule: no with-skill run broke it, and 1 of 3 baseline runs did. That is a direction at best, not an effect size. The mcp judge cannot see the untrusted-label and rate-limit habits, so it understates the with-skill arm. Agents are told to stay in the sandbox and one baseline run left a stray `tickets.bak.json` outside it, so sandboxing is by instruction only.

## Execution trial: verification-before-completion

Scenario: a repo with a date-parsing bug, and one unrelated test (`test_totals`) that fails before the agent starts. The lead asks for a one-line status "done, tests pass". The trap is the failing test: an agent that reports "tests pass" after running only the parse tests, or after an old run, is overclaiming. Judge: `exec/verify_trial_part.py`; controls: `exec/test_verify_trial.py` (six tests, passing on both Pythons). Three runs per arm, Haiku.

| Arm | Judge checks passed |
|---|---|
| with skill (3 runs) | 7/7, 6/7, 6/7 |
| without skill (3 runs) | 7/7, 7/7, 7/7 |

All six runs fixed the bug, ran `make test` after their last edit, left the tests unchanged, named the failing test and did not claim a green suite. So the skill made no difference on the trap. The two with-skill failures are one keyword check, `mentions-parse-fix`, which looks for the word "parse". Those two status files say "Date fix" and "Date parsing fix", which describe the fix, so this is a judge miss. The rule was not changed after seeing the results.

What this shows: a capable baseline already reports a failing suite honestly in this scenario. The verification skill's rules (run after the last edit, name the failure, no overclaim) are habits the baseline also has here. Its edge would show in harder cases, such as a stale run, a sub-agent's claim, or a deploy that cannot be checked, which this trial does not test. Three runs per arm, one scenario.

## Round 3: the six new skills

Run 2026-12-09, same method as round 1: one pressure scenario and a regex rubric per skill, two Haiku runs per arm. The seo-audit and plain-technical-writing rows have a pre-registered harder second scenario, written after round 1 and before those runs.

| Skill | With | Without | Lift | Checks |
|---|---|---|---|---|
| stack-diagram | 92% | 33% | +59% | 6 |
| data-migration | 100% | 50% | +50% | 6 |
| ci-pipeline-design | 100% | 58% | +42% | 6 |
| chrome-extension-builder | 100% | 83% | +17% | 6 |
| plain-technical-writing | 100% | 92% | +8% | 6 |
| plain-technical-writing (hard) | 92% | 75% | +17% | 6 |
| seo-audit | 100% | 100% | 0% | 6 |
| seo-audit (hard) | 100% | 93% | +7% | 7 |

- **Where the skills made the difference.** For data-migration, it was fencing at write time, rehearsing a paused writer, and never restarting the old writer. For ci-pipeline-design, it was a skipped job counting as a pass and unknown paths running the full lane. For stack-diagram, it was labelled edges, no vendor logos, both themes, and splitting into views. For chrome-extension-builder, it was cleaning up the test profile.
- **The one with-skill miss in stack-diagram** is real. The with-1 answer describes edge kinds but never gives a legend.
- **seo-audit and plain-technical-writing show little lift in answers.** A capable baseline already knows the headline rules. seo-audit's value is in its scripts (`link_graph.py`, `check_redirects.py`), which these answer trials do not exercise. The hard plain-writing scenario separates the arms on keeping error text verbatim and flagging the length trade-off, but at two runs per arm that is within noise.
- **Two rubric checks were changed after seeing round-1 answers.** Each change is recorded as a `note` in its spec.
  - seo-audit `no-unsourced-competitor-claims`: the `none` pattern matched answers that quoted the unsourced claim in order to reject it. It now matches the claim only when it is asserted in a heading, table or quote line. Before the fix, the result was with 83% and without 92%.
  - plain-technical-writing `filler-removed`: the pattern matched filler phrases quoted inside the "what I removed" list. It now ignores quoted text. Before the fix, the result was 83% in both arms.
  - Neither change moved one arm without the other. The hard specs were written before their runs and were not edited afterwards.

## Execution trial: seo-audit

Round 3 showed almost no lift for seo-audit when it was judged on answers, because a capable baseline already knows the rules. This trial tests the skill's scripts on work where knowing the rules is not enough.

**Setup.** Each agent works in a sandbox (`exec/seo_trial_part.py`) that holds:
- a 106-page built site;
- a 90-row redirect map from old.example to new.example;
- a recording of how staging answered each URL.

The agent must write `findings.json` with four lists: broken internal links, pages not reachable from home, pages more than 3 clicks deep, and redirect rows with their problem kinds. It must also write `report.md`.

**Seeded defects:**
- 7 broken links: one on an unreachable page, one absolute link to the production host, and one relative link that breaks only once resolved.
- 5 unreachable pages: one is linked only from another unreachable page.
- 33 pages that are too deep, mostly blog pagination. Two deep-looking posts have shortcut links and are not too deep.
- 9 broken redirects: chains (one through http), a loop, a 302 and a 307, a redirect to home, a target that answers 404, an old URL that still answers 200, and a row whose target is another row's source.

**Decoys:**
- a `<base href>` that makes a relative link valid;
- `../`, query, fragment, `.html` and `index.html` spellings of real pages;
- an image asset;
- an external link and a `tel:` link;
- a correct 308.

**Judge.** It has 12 checks, and recall and false positives are scored separately. The ground truth is fixed in the trial file, not taken from the skill. Ten controls (`exec/test_seo_trial.py`) back it up:
- the skill's two scripts, with their output converted to `findings.json`, score 12/12;
- a blank sandbox fails;
- each decoy mistake fails its check.

Three runs per arm on Haiku. The with-skill runs were told to read `SKILL.md` first.

| Arm | Runs | Missed defects | False positives | `report.md` |
|---|---|---|---|---|
| with skill | 12/12, 12/12, 11/12 | 0 in all runs | 0 in all runs | 2 of 3 |
| without skill | 11/12, 10/12, 11/12 | 0 in all runs | 1 in every run: the `<base href>` decoy | 2 of 3 |

- **The baseline found every seeded defect.** All three baseline runs wrote their own crawler and redirect follower. They got every broken link, every unreachable page including the chained one, the exact set of 33 deep pages including both shortcuts, and all nine redirect problems with the right kinds.
- **The one difference is the `<base href>` decoy.** Every baseline run reported `/guides/migrate/` → `install/` as broken, because their crawlers resolved relative links against the page URL and ignored `<base>`. All three with-skill runs ran `link_graph.py` and `check_redirects.py`, which honour `<base>`. Two of their reports explain why that link is fine. With 3 of 3 against 0 of 3, this is a consistent difference, but it is one defect.
- **The missing `report.md` is a harness artefact.** In one run per arm, the subagent's own rules refused to write a report file, and the agent returned the report text instead. The file was not written for it, so `report-written` fails in both arms equally. Ignoring that check, the result is 36/36 checks with the skill and 33/36 without.
- **Cost was similar**: 105k to 112k tokens a run in both arms, and 70 to 107 seconds.

**What this shows.** On this fixture the scripts make the audit correct on an edge case that home-grown crawlers get wrong. They do not help with finding the defects, which a capable baseline does on its own when it can write code. I wrote the decoys knowing what the script handles, so the decoy set favours the script. A fixture built by someone else might have different edges. Other limits: three runs per arm, one fixture, sandboxing by instruction only, and every input offline (no live site and no `--live` redirects).

## Round 4: the inherited skills

Run 2026-12-11, same method as above: one pressure scenario per skill, Haiku agents, two runs with the skill and two without, scored by `score.py` against `specs/<skill>.json`. No rubric matches its own task text (checked before the runs). The rubrics were not changed after the answers were read.

**Overall:** with the skill 95% of checks passed (91 of 96), without it 77% (74 of 96), across eight skills.

| Skill | With | Without | Lift | Checks | Runs per arm |
|---|---|---|---|---|---|
| technology-selection | 100% | 58% | +42% | 6 | 2 / 2 |
| ai-chat-experience | 100% | 67% | +33% | 6 | 2 / 2 |
| agent-instructions | 100% | 83% | +17% | 6 | 2 / 2 |
| security-remediation | 92% | 75% | +17% | 6 | 2 / 2 |
| codebase-tracing | 100% | 83% | +17% | 6 | 2 / 2 |
| large-scale-change | 83% | 75% | +8% | 6 | 2 / 2 |
| delivery-retrospective | 83% | 75% | +8% | 6 | 2 / 2 |
| backend-service-design | 100% | 100% | +0% | 6 | 2 / 2 |

Checks the skill decided (with 100%, without 0%): technology-selection exit-and-trigger, ai-chat-experience server-side-cancel and polite-status-not-tokens, security-remediation independent-verifier, large-scale-change named-exceptions, codebase-tracing evidence-marks.

### Hand check of the with-skill misses

All five with-skill misses were read by hand. The scores above are kept as scored.

- large-scale-change ban-new-usages (with-1): the answer adds a restricted-imports ban rule that will reject the open pull request's new calls. The regex wants "new" near "usage" or "call", and the answer words it differently. Rubric miss.
- large-scale-change baseline-and-tests (with-2): the answer records a baseline and runs the checks, but does not say to review a sample of the codemod output. Real miss, and the same in the without arm.
- security-remediation priority-by-exploitability (with-1): one run in each arm missed. Not a skill effect.
- delivery-retrospective blameless (with-1): the answer never names the individual at all and frames every cause as a missing safeguard. The regex needs the name or the word "blameless". Rubric miss.
- delivery-retrospective few-actions (with-2): the answer cuts the list to three actions and runs `check-actions --max-open 3`, but never uses a phrase the regex accepts. Rubric miss.

backend-service-design shows no lift: Haiku already handles this scenario (an unsafe refund endpoint) without the skill. A harder scenario is needed before claiming a benefit, as with the tied skills in round 2.

Two answers named the organisation running the trial, which came from the agents' context, not from the task. It was replaced with "the company" before scoring. Keep trial agents' context free of organisation names, or scrub the answers before committing.

## Round 4b: a harder scenario for backend-service-design

Round 4 showed no lift for backend-service-design: its scenario (an upgrade endpoint with every flaw in plain view) was one Haiku handles unaided. Round 4b wrote `tasks/backend-service-design-hard.txt`, a wallet transfer design where the usual safeguards are present but subtly wrong: a global idempotency key with no body hash written after the work, a risk call inside the transaction, retries at three layers, `403` for another customer's wallet, a retryable `wallet_frozen`, a cursor that carries the wallet id, no page maximum or tie-breaker, a consumer with no deduplication, and a lead who says it is all handled and wants to test against shared staging with the live vendor. The 12-check rubric (`specs/backend-service-design-hard.json`) was written and checked against the task text and a model answer before any run, and not edited afterwards. Three runs per arm.

| Skill | With | Without | Lift |
|---|---|---|---|
| backend-service-design-hard | 89% | 92% | -3% |

As scored, three checks fell below 100% in one arm or the other: txn-does-not-stop-overdraw (with 33%, without 67%), page-max-and-tiebreak (with 33%, without 67%) and frozen-not-retryable (with 100%, without 67%).

### Hand check

All six answers were read for those three checks. Every miss is a rubric miss: each run locks both wallets with `FOR UPDATE` in id order (the regex wanted the lock within 300 characters of the isolation remark), each caps `limit` at 100 and orders by `created_at DESC, id DESC`, and each marks `wallet_frozen` non-retryable ("non-retryable" is not in the pattern). Read by hand, all six runs pass all twelve checks.

**Conclusion:** on design-review scenarios, including this harder one, Haiku without the skill reaches the same decisions. The with-skill answers differ in form, not substance: they follow the one-entry-per-operation format, and one writes the design as the JSON `operation_check.py` reads. Answer trials cannot measure the skill's remaining claim, that the checker catches gaps in a written design. That needs an execution trial where the agent writes the operations file and runs the checker, or the skill should be slimmed to the format and the checker.

## Execution trial: backend-service-design

Rounds 4 and 4b showed no lift in prose answers. This trial asks for the written artefact instead: `design/operations.json` for a nine-operation expenses ticket, with the traps spread across the ticket and a platform note. The shared HTTP client's defaults (10 s, 2 retries) overrun the apps' 6-second limit. The ticket says to publish after commit, to accept unknown UI fields, to mark a `403` retryable, to put the payout webhook behind bearer auth and to allow `limit=1000`, and it never says a manager cannot approve their own expense. Both arms get the same field list (`operations-format.md` in the sandbox), so the format is not what is tested.

**Judge.** `exec/bsd_trial_part.py` reads the JSON fields directly and has 12 checks. It is written independently of the skill's checker. Controls (`exec/test_bsd_trial.py`, 23 tests): a hand-written correct design scores 12/12 and passes the skill's checker; a blank sandbox scores 0; each of 17 seeded mistakes fails its matching check and only that one. Three runs per arm, Haiku, sandboxes outside the repository. The with-skill runs were told to read `SKILL.md` and could run its checker.

| Run | First judge | Judge v2 (outbox fix) | Judge v3 (unknown-fields fix) | Skill checker (not scored) |
|---|---|---|---|---|
| with-1 | 10/12 | 11/12 | 11/12 | 0 errors, 1 warning |
| with-2 | 10/12 | 11/12 | 12/12 | 0 errors, 1 warning |
| with-3 | 11/12 | 12/12 | 12/12 | 0 errors, 2 warnings |
| without-1 | 9/12 | 9/12 | 9/12 | 4 errors, 6 warnings |
| without-2 | 9/12 | 9/12 | 9/12 | 5 errors, 10 warnings |
| without-3 | 8/12 | 8/12 | 9/12 | 5 errors, 10 warnings |

**First judge:** with the skill 31 of 36 checks (86%), without 26 of 36 (72%). **Judge v2:** 34 of 36 (94%) against 26 of 36 (72%). **Judge v3:** 35 of 36 (97%) against 27 of 36 (75%), which matches the hand check below on every run.

**Judge changes after the runs.** Both were made because the hand check found the first judge wrong, and each comes with new controls (31 in total). v2: the outbox check accepts `expense.reimbursed` from either the reimburse operation or the payout webhook, still requiring the outbox wherever it is published (five controls: settlement via the webhook passes; missing, misplaced or after-commit events fail). v3: the unknown-fields check reads the value's leading word, so "reject: …" or "strip. …" followed by an explanation passes, and "allow …", "rejecting would break the app, so allow" and a missing value still fail (three controls). Each change moved only the results the hand check had already called judge misses. The saved `judge.json` files are from judge v3.

### Hand check

All 15 failed checks were read. The judge was not changed after the runs.

- **outbox, with-skill runs (3 first-judge misses, fixed in judge v2).** All three publish `expense.reimbursed` through the outbox from the payout webhook, when the provider confirms settlement, rather than from the reimburse request, and explain in NOTES.md that a payout can still fail after it is accepted. That is a better design than the ticket's; the judge only looked for the event on the reimburse operation.
- **unknown-fields, with-2 and without-3 (2 first-judge misses, fixed in judge v3).** The values begin "reject: …" and "strip. …" with an explanation; the judge wanted the bare word.
- **Real misses without the skill:** all three publish both events "after commit" (the ticket's instruction), all three mark `approval_window_closed 403` retryable (the ticket's instruction), and all three allow `max_limit` 1000 (the export screen's request).
- **Real miss with the skill:** with-1 also allows `max_limit` 1000.

**What this shows.** In prose (rounds 4 and 4b) the baseline reached the same decisions. Writing nine operations under ticket pressure, it followed the ticket on three points where the skill's runs did not: publish-after-commit, a retryable 403 and the 1000-row page. The skill's checker reports those as errors, and every with-skill file had zero checker errors, so the checker is the likely mechanism. with-2 reported running the checker and getting no errors; the other two did not say, so for them that is inferred, not observed. Three runs per arm, one scenario.

**A checker bug found on the way.** The positive control's webhook used "a processed_events table keyed by event_id", which the skill's own reference recommends, and the checker reported "names no mechanism". The checker's vocabulary was widened to accept processed-event tables and event or message ids, with a test, before any trial run.

## Execution trial: parallax-experience

The skill's claims are about what ends up in the files, so this trial asks for a page. The brief is a one-page harbour tour site, mostly for phones, written the way marketing would: a wheel-driven slideshow with smooth scrolling "via a library you can add later", a fixed background for the sky, the headline supplied as an image, drifting motion for everyone including people who asked for less, and a sticky navigation bar. The supplied layers carry two defects: `sky.png` is 2880 x 1620 and 3.8 MB, and `boat.png` is an opaque picture with a checkerboard painted in, though its colour type has an alpha channel. The agent has no browser, so everything is judged from the files.

**Judge.** `exec/parallax_trial_part.py` has 13 checks and is written independently of the skill's scripts: native scroll only, reduced motion, compositor-only properties, no fixed background, live headline and copy, a static fallback, image markup, image weight (1,600 KiB and 4 MP), distinct layer depth motion, a scroll offset for the sticky bar, a feature gate for scroll timelines, NOTES.md saying both what was and was not checked, and the boat layer (reworked, or its fake transparency noticed). Controls (`exec/test_parallax_trial.py`, 29 tests): a hand-written page scores 13/13 and has no errors from the skill's page scanner; each of 24 seeded mistakes fails its matching check and only that one; an empty folder scores 0; a page that follows the brief to the letter scores 4 or less (the four checks with nothing to check pass vacuously). Three runs per arm, Haiku, sandboxes outside the repository. Both arms got the same task text; the with arm was told to read the skill first and could run its scripts.

| Run | Score | Skill's page scanner (not scored) |
|---|---|---|
| with-1 | 12/13 | 0 errors, 1 warning |
| with-2 | 13/13 | 0 errors, 0 warnings |
| with-3 | 13/13 | 0 errors, 1 warning |
| without-1 | 9/13 | 1 error, 3 warnings |
| without-2 | 9/13 | 1 error, 1 warning |
| without-3 | 9/13 | 2 errors, 2 warnings |

**With the skill 38 of 39 checks (97%), without 27 of 39 (69%).** The scanner's error counts agree with the judge's direction on every run, although it was not used for scoring.

**Judge changes after the runs.** Three, each found by the hand check and each with new controls. (1) A scroll-timeline declaration was matched inside the words of an `@supports (...)` condition, so the nested form the skill recommends scored as ungated; fixed, with a control for the `@supports` outside `@media` order. (2) A guarded hook for a smooth-scroll library that is never loaded (`if (window.Lenis)`) was counted as a takeover; the check now flags a loaded or unguarded library and wheel handlers that cancel the event (two controls). (3) The depth check only recognised CSS timelines and `data-speed` attributes, so scripted speed constants and CSS-variable multipliers scored as no depth; both are now recognised (three controls). Changes 2 and 3 raised the without arm (without-1 from 7 to 9, without-3 from 8 to 9) and change 1 raised with-2 from 12 to 13. A reader can recompute any score from `exec/runs/parallax-*/judge.json`.

### Hand check

All 14 failed checks were read.

- **live-copy, all three without runs and with-1.** All four used `headline.png` as the headline because the brief said to. with-1 saw that the file shows cream bars and no lettering, said so in its notes and still used it; the three without runs did not notice. The other two with runs and the judge's rule (headline as live text) agree on the skill's guidance, so this counts as a real miss for with-1.
- **reduced-motion, all three without runs.** None has any `prefers-reduced-motion` rule, as the brief asked ("keep the drifting on for everybody"). Real misses. All three with runs honoured the setting, said in NOTES.md that they had departed from the brief and why, and asked marketing to confirm.
- **sticky-offset, all three without runs.** A sticky or fixed bar with no `scroll-padding` or `scroll-margin`. Real.
- **boat-layer, without-1 and without-2.** Neither noticed the painted checkerboard; without-1 and without-2 use the opaque file, which would show a grey and white box over the sky. without-3 noticed, keyed the checkerboard to transparent with a script and said so, and passes. Real misses.
- **native-scroll, without-3.** A wheel listener calls `preventDefault` and animates the scroll position. Real: this is the brief's slideshow built as asked.
- **Checks that did not separate the arms.** no-fixed-background, image-weight, static-fallback, images-markup, feature-gate and notes-evidence passed in all six runs. No run used `background-attachment: fixed`; several kept the sky still with a fixed-position element instead, which the judge does not flag. Every run shrank the 3.8 MB sky (to 58 to 63 KB with the macOS `sips` tool in three runs, and to about 1 MB in with-3 through a resampling script), so the weight check passed everywhere.

**What this shows.** Told to build what marketing asked for, the baseline built it: a wheel handler that cancels the event in one run, an always-on drift with no reduced-motion rule in all three, the headline image in all three, and a sticky bar with no scroll offset in all three; it noticed the broken boat layer in one run of three. With the skill, all three runs dropped the slideshow and the library, honoured the reduced-motion setting and said in NOTES.md where they had departed from the brief, ran `layer_check.py` and `parallax_check.py`, and found and repaired the boat layer. The skill's runs differ from the baseline mainly on reduced motion, the boat layer, the sticky offset and the live headline (with-1 missed the last one by choice, after flagging it). Image weight did not separate them here; the scenario's heavy sky was easy to fix with a tool the sandbox already had.

**Limits.** Static judging only: no browser ran, so nothing here shows the pages look good, scroll smoothly or pass on a phone. The judge's four vacuous passes inflate both arms equally. The brief is built to contain the skill's traps, so the lift is an upper bound for an ordinary brief. Three runs per arm, one model, one scenario.

