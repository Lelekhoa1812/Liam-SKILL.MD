---
name: continuous-refine-loop
description: "Runs a goal loop from any coding agent. State the goal and its acceptance checks, then keep cycling Investigate, Design, Implement, Execute, Test, Evaluate, Audit, Repair, Refine and Revalidate, recording each stage in a journal, until the checks pass on a fresh run or a stop rule applies. Also runs hands-off for an orchestrator: builds one story, ticket or bug fix end to end without questions and writes a machine-readable status (running, done, blocked, failed). Use when the user asks for a /goal loop, says keep going until the tests, audit or acceptance criteria pass, wants a change carried through to verified completion rather than declared done after one pass, or hands over a story to implement end to end autonomously. For a large change across many files use large-scale-change."
---

# Continuous refine loop

A goal is not finished because the code compiles or one test passes. This skill keeps an agent on one stated goal through a fixed engineering cycle until the goal's acceptance checks pass on a fresh run, or until a stop rule hands the decision back to the user. Each stage leaves evidence in a journal, and the journal, not the agent's own sense of progress, decides whether the loop continues.

The cycle is: **Investigate → Design → Implement → Execute → Test → Evaluate → Audit → Repair → Refine → Revalidate**, then the next iteration starts at Investigate if the goal is not met.

## When to use

- The user sets a goal to pursue continuously: "keep going until ...", "run a /goal loop", "don't stop until the tests and the audit pass".
- A change needs repeated verification: a bug with several causes, a migration, a refactor with checks, a feature that must work in the running app.
- Not for a one-line answer or a single edit with an obvious check. Use the normal workflow there.

## Starting a goal from any agent

1. **Write the goal contract before any edit.** It holds the goal in one sentence, the acceptance checks as commands or observable outcomes, what is out of scope, and the budget. Keep it short and put it where the user can read it.
2. **Create the journal** outside the source you are changing, in an ignored folder such as `.goal-loop/`:
   `python3 "<skill-dir>/scripts/loop_state.py" init .goal-loop/journal.jsonl --goal "<goal>" --max-iterations 5 --stall-after 2`
   `<skill-dir>` is the folder that contains this SKILL.md. Do not commit the journal unless the user asks.
3. **Keep the session running.** If the agent has a native goal or loop command, such as `/goal` where it exists, use it so the session continues without the user restarting it. The cycle and the journal are the same on every host.
4. **Run the cycle.** Before each stage, run `next` to confirm the stage due. After it, `record` the stage with its evidence.
5. **Ask `decide` after every Revalidate**, then act on its answer: `continue` starts the next iteration at Investigate; `complete` ends the loop and reports; `stop_budget`, `stop_stalled` or `stop_requested` end it and report what is still open.

## The stages

Full definitions, the evidence standard and a worked example are in [references/stages.md](references/stages.md). Read it before the first iteration.

| Stage | Produces | Record with |
| --- | --- | --- |
| Investigate | The facts now: code read, failing output, constraints | a summary naming the files and output read |
| Design | The smallest change that meets the goal | the approach and the alternative rejected (or skip with a reason) |
| Implement | The edit | the files changed |
| Execute | The program runs: build, start, or run the feature | the command and its exit status |
| Test | The automated checks | pass and fail counts, and the failing test names |
| Evaluate | Every result compared with the acceptance checks | `--findings N`: problems found |
| Audit | Review of correctness, security, data and regressions the tests do not cover | `--findings N`: problems found |
| Repair | A fix for each finding | which findings were fixed and how (or skip, only if Evaluate and Audit were clean) |
| Refine | Simplification with no behaviour change | what was tidied (or skip with a reason) |
| Revalidate | Every check re-run from scratch in this iteration | `--acceptance pass\|fail --open-findings N --signature "..."` |

Command shape:

```bash
python3 "<skill-dir>/scripts/loop_state.py" next .goal-loop/journal.jsonl
python3 "<skill-dir>/scripts/loop_state.py" record .goal-loop/journal.jsonl Test done --summary "pytest: 12 passed, 1 failed (test_last_page)"
python3 "<skill-dir>/scripts/loop_state.py" record .goal-loop/journal.jsonl Evaluate done --summary "1 of 3 acceptance checks fails" --findings 1
python3 "<skill-dir>/scripts/loop_state.py" record .goal-loop/journal.jsonl Revalidate done --summary "pytest: 13 passed; build ok" --acceptance pass --open-findings 0
python3 "<skill-dir>/scripts/loop_state.py" decide .goal-loop/journal.jsonl
```

The script exits with code 2 and a reason when a record is refused, so read its message and correct the stage rather than retrying the same command.

## Rules

- **The order is fixed.** The script refuses a stage that is out of turn. Do not record a stage you did not run, and do not run a stage out of turn to get around a refusal.
- **Every record states its evidence.** A summary such as "looks good" is not evidence. Name what ran and what it returned. The script refuses an empty summary.
- **Only Design, Repair and Refine may be skipped**, each with a reason. Repair may be skipped only when Evaluate and Audit in the same iteration both completed with zero findings.
- **Revalidate is never skipped.** It re-runs the checks from scratch. A pass counts only if it ran in this iteration, not if it ran earlier.
- **Only `decide` declares completion.** Never mark the goal complete from your own judgement.
- **Stop and ask the user** when a stage needs a choice only they can make, credentials, or a destructive action, and record that with `stop --reason`.
- **Keep the signature short**, such as the names of the failing tests. When the same signature fails in `stall-after` iterations in a row, `decide` stops the loop rather than letting it repeat the same fix. Changing the approach is the right response to a stall, not a fourth attempt at the same one.
- **Budgets.** The default is 5 iterations. Raise it only when the goal contract gives a reason.
- **Secrets.** Never write credentials, tokens or personal data into a summary, a signature or the journal.

## Reporting

- On `complete`: state each acceptance check and its recorded result, the files changed, what was not verified, and the number of iterations.
- On `stop_budget` or `stop_stalled`: list the open findings, the last signature, and the decision the user must make next.
- On `stop_requested`: give the reason recorded in the journal.

Do not claim the goal is met unless the journal shows a passing Revalidate with no open findings.

## Running hands-off

When another agent, a scheduler or a CI job hands over one story or fix and nobody is watching, the cycle is the same, but the run never asks mid-way: a decision only a person can make becomes `stop --reason "<the exact question>"`. After every `decide`, write the status the caller reads with `loop_state.py status <journal> --write <status-file>`. Read [references/orchestrator-contract.md](references/orchestrator-contract.md) before a hands-off run: it lists what the hand-over must contain, the status fields, how each decision maps to `running`, `done`, `blocked` or `failed`, and the final report.

## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
