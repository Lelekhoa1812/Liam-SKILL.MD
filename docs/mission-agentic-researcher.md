# Mission: ship `agentic-researcher`

A durable goal for `continuous-refine-loop`. It runs separately from the library audit in [mission.md](mission.md), which another session owns. Each item has a Definition of Done (DoD) that a fresh run can check. Work the cycle Investigate, Design, Implement, Execute, Test, Evaluate, Audit, Repair, Refine, Revalidate until every DoD holds or a decision belongs to the owner.

## Goal

A portable skill that lets any coding agent run a research programme autonomously, for days if needed, on any topic: mathematics, physics, computer science, biology, chemistry, social science or engineering. The researcher gives one prompt. The agent grills them through the structured question tool, writes a charter, then loops: scout the literature, form hypotheses, preregister experiments, run them, check the instrument, analyse, red-team, replicate and grade every claim. A human supervises through digests and question dialogs. The skill sets **no fixed budget** on iterations, time or tokens. Only the human's charter, safety gates and convergence decide when it pauses.

## What the bare agent gets wrong (the gap this skill closes)

Evidence from the research notes, each traced to a source in `skills/agentic-researcher/references/sources.md`:

1. Declares a finding after one run: no preregistration, no seed variance, no replication.
2. Edits the evaluator, the test or the timeout so the result passes (reward hacking).
3. Cites papers it never read, or that do not exist.
4. Loses the thread across context windows and sessions; repeats dead ends.
5. Stops when the first plausible answer appears, or loops on the same failed idea.
6. Asks the human in chat text, which stalls an unattended run, or never asks at all.
7. Uses one verification method for every domain (for example "it compiled" for a proof).
8. Runs dual-use biology or chemistry steps, spends money or contacts people without approval.

## Definitions of done

### D1. Skill content
- `skills/agentic-researcher/SKILL.md` under 500 lines, portable frontmatter, ends with the canonical `## Git attribution` section.
- Covers: intake and charter, autonomy contract, the research cycle mapped onto the ten engineering stages, no-budget continuation rules, stall-to-pivot, supervision through structured questions only, multi-day continuity per host, subagent fan-out, domain verification, claim grading, final report.
- Every reference file is linked from SKILL.md with a line saying when to read it. Reference files over 150 lines open with a table of contents.
- Names other skills as optional collaborators (`ask-before-deciding`, `elicitation-judgement`, `continuous-refine-loop`, `systematic-debugging`, `verification-before-completion`, `handoff`, `adversarial-review`, `no-polling-loops`) with a fallback when they are not installed.

### D2. Scripts (standard library only, each with `--help`)
- `lab.py`: workspace ledger. Init, resume brief, hypotheses, preregistration with a content hash lock, results that refuse a changed preregistration, claim grading enforced by evidence, sources with verification status, human questions, stage order, `decide` that never returns a budget stop, digest, workspace audit.
- `runner.py`: runs one experiment with a timeout, captures command, environment, seed, git commit, exit code, wall time, stdout and stderr, and writes `run.json`.
- `stats.py`: summary, bootstrap confidence interval, permutation test, effect size, Holm and Benjamini-Hochberg corrections, from CSV or JSON input.
- `scholar.py`: checks a citation (DOI, arXiv id or title) against public scholarly APIs, and searches them, with polite rate limits and a truthful user agent. Network-free mode for tests.

### D3. Evaluation
- `evals/agentic-researcher/` holds unit tests for every script, run with `python3 -m unittest discover -s evals/agentic-researcher`, all passing.
- `trigger-queries.json` with at least 8 should-trigger and 6 near-miss prompts.
- A behavioural benchmark: seeded research tasks with planted traps (data leakage, a fake citation, a flaky metric, an evaluator that can be edited, a conjecture with a small counterexample). A scorer grades a workspace. Run with and without the skill on the same model; the skill must beat the bare agent on the trap score, or the gap is recorded and the skill revised.

### D4. Quality gates
- `python3 scripts/validate.py --strict` passes.
- An adversarial review of the skill and scripts finds no open Critical or High defect.
- Brand-neutral: no company, client or personal names, no absolute local paths.

### D5. Release
- README catalogue row, badge count, plugin metadata, CHANGELOG line.
- Site data regenerated (`node site/scripts/generate-data.mjs`) and committed.
- Committed by name (never `git add -A`), no agent attribution, pushed to `origin/main`, walkthrough site redeployed to Vercel.
- Scratch research notes stay outside version control and are removed when the mission closes.

## Stop rules
Stop and ask the owner through the structured question tool when a decision is theirs (scope, licensing, credentials, anything irreversible). Otherwise continue until every DoD holds on a fresh run.

## Status (2026-12-09)

| DoD | State | Evidence |
| --- | --- | --- |
| D1 Skill content | Met | `skills/agentic-researcher/` (SKILL.md 174 lines, 10 references, report template) |
| D2 Scripts | Met | `lab.py`, `runner.py`, `stats.py`, `scholar.py`, standard library only |
| D3 Evaluation | Met as worded, not as hoped | 193 unit tests pass; 8 should-trigger and 6 near-miss queries; nine benchmark rounds (136 runs: v3 with opaque instruments, a leakage trap and 3 runs per arm; v4 with three sessions and a colleague's changes between them; rounds 5 to 9 adding a placebo arm, six new traps, two multi-step tasks and process measures) tie on outcomes, with no traps fallen in any arm. The placebo arm, a neutral guide of similar length, scores the same as the bare and skill arms, so the benchmark is at its ceiling on these tasks and cannot show a skill effect (`evals/agentic-researcher/bench/RESULTS.md`). The skill costs about twice the tokens per session in v4, and about 1.3× the tokens, 2.6× the tool calls and 4× the time of the bare arm in rounds 8 and 9, for the same score. The gaps each round exposed are recorded and fixed (freeze without approval, pooled effects, pooled ledger values) |
| D4 Quality gates | Met | `validate.py --strict` clean; adversarial review found 17 issues; 16 fixed with regression tests, and the one by-design item (`equivalent` relabelling) now also reports `ci_excludes_zero`; identity limits documented in `references/rigor.md` |
| D5 Release | Met | Pushed to `origin/main`; walkthrough site redeployed |

Open: what a single-session benchmark cannot reach, namely multi-day programmes with repeated resumes, weaker models, instruments that cannot be imported, and human raters of digest quality (end of `RESULTS.md`).
