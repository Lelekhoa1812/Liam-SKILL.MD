# Triage, routing and the loop

Read this when you triage findings, run `scripts/triage.py`, or decide where a kept finding goes.

## Contents

- Findings file format
- Verdicts
- Evidence rules
- Routing
- Verification-gap rules
- Loop cap
- Worked example

## Findings file format

`scripts/triage.py` reads one JSON object with a `findings` list. Each finding:

| Field | Required | Meaning |
| --- | --- | --- |
| `lens` | yes | Which lens produced it: `blind-intent`, `edge-case`, `acceptance`, `maintainer`, `verification-gap`, or another name you used |
| `summary` | yes | One sentence stating the problem |
| `evidence` | yes | `file:line`, a quoted line, or a command with its output |
| `verdict` | yes | `real`, `probably-real`, `probably-false` or `false` (set during triage, not by the lens) |
| `route` | for kept verdicts | `intent_gap`, `bad_plan`, `patch` or `defer`. Leave it out for discarded verdicts |
| `file`, `line` | no | Where the problem is. Use `null` when the lens had no location |
| `severity` | no | Accepted and counted, then ignored |

## Verdicts

Assign exactly one verdict per finding, after you have checked it yourself.

- **real**: you reproduced it, or the code at the cited line plainly does what the finding says and the situation is reachable.
- **probably-real**: the evidence supports it, but one step is unchecked, such as a caller you did not open. Keep it, and say what would settle it.
- **probably-false**: the evidence points the other way, or the situation looks unreachable, but you have not ruled it out. Discarded, but listed so a person can overrule it.
- **false**: the evidence refutes the claim: the guard exists at the cited line, the input cannot arrive, or the cited code does not say what the finding says. Discarded.

Two tie-breaks:

- Unsure between `probably-real` and `probably-false`: choose `probably-real` and spend one cheap check (open the caller, run the test). Reason: dropping a real defect costs more than one extra check.
- A finding you cannot ground in a file, a line, a command or a quoted line is `false`. Its `evidence` field still has to say what you checked and why it found nothing. Reason: a claim kept on trust gets acted on later with nothing to check it against.

Reviewers' severity does not feed into the verdict. Triage decides from evidence alone.

## Evidence rules

- Open the cited code yourself before you set a verdict. A lens's quotation is a pointer, not proof.
- **Loud failure on an unshown situation is correct behaviour.** Code that raises, asserts or rejects when handed an input the contract forbids is working as designed. Mark the finding `false` unless you can show a real caller that sends that input. The reason: a guard that fires on impossible input is the guard doing its job, and a finding that treats it as a defect would push the author to remove a safety check.
- Search the repository for a symbol before you claim that a check, a test or a caller does not exist.
- Quote the evidence in the findings file. A later reader should be able to re-check the verdict without rerunning the review.

## Routing

Each kept finding goes to exactly one route.

| Route | Meaning | Next action |
| --- | --- | --- |
| `intent_gap` | The spec, plan or request does not say what should happen, and the code cannot be judged without knowing | Ask the user with your agent's structured question tool (for example `AskUserQuestion` in Claude Code or `AskQuestion` in Cursor). If none exists, ask one consolidated question in chat. Do not pick the answer yourself |
| `bad_plan` | The code matches the plan, but the plan is wrong | Return to design: amend the plan, then re-implement. Use [project-planner](../../project-planner/SKILL.md) or [elicitation-judgement](../../elicitation-judgement/SKILL.md) if the amendment is a design choice |
| `patch` | The plan is right and the code does not do it | Minimal fix by the original implementer. Then re-review only the changed code and the open findings |
| `defer` | Real, but not in scope for this change | Record it with an owner and a reason, then stop. Do not fix it in this loop |

Rules for choosing:

- When unsure between `bad_plan` and `patch`, choose `bad_plan`. Reason: a patch applied to a wrong plan hides the wrong plan, and the next review finds the same defect in another place.
- When the spec and the code disagree and the spec does not say which is right, the route is `intent_gap`, not `patch`. Reason: picking one side silently decides a product question.
- A finding can be `real` and still be `defer`. Use `defer` only for scope, never to avoid a fix that is cheap and in scope.

## Verification-gap rules

A verification gap is a request to add or change one test that would fail if the changed behaviour broke. A test in one of the classes below does not close a gap, so report the behaviour as an unverified gap (`real`, unless it is covered elsewhere):

- **Source-text assertions.** A test that reads the source file and checks that a string or a line is present. It passes when the code is wrong.
- **Mock-only assertions.** A test where the thing under test is replaced by a mock, and the assertion checks only that the code called the mock. Nothing real runs.
- **Vacuous assertions.** An assertion that is always true, such as checking a result against itself, or asserting that no exception was raised in code that cannot raise.

Search the repository for the changed symbol before you claim no test exists. A test that calls the symbol under a different name is still coverage.

## Loop cap

The loop is: review, triage, route, fix, re-review changed code and open findings. Each re-review after a fix is one loopback.

- The cap is **five loopbacks** per change. Pass the number already used with `--loop-count`.
- At the cap, `scripts/triage.py` turns `patch` and `bad_plan` into `escalate`. A person decides what happens next: accept the risk, re-scope, or start a new change.
- Reason for the cap: a review loop that keeps finding new things at each pass is usually a plan or a design problem, and more patches make it worse. Five passes is enough to show whether the fixes converge.

`intent_gap` and `defer` are not counted against the cap. They wait for a human, so the loop does not spin on them.

## Worked example

Three lenses reviewed a change that adds retry to a payment call.

```json
{"findings": [
  {"lens": "blind-intent", "summary": "Retry may repeat a charge", "file": "pay/client.py", "line": 42,
   "evidence": "pay/client.py:40 passes idempotency_key=req.key to the call at line 42", "verdict": "false"},
  {"lens": "edge-case", "summary": "Empty batch raises IndexError", "file": "pay/batch.py", "line": 17,
   "evidence": "caller pay/run.py:9 returns early when the batch is empty", "verdict": "false"},
  {"lens": "acceptance", "summary": "Retries 5 times; CAP-03 allows 3", "file": "pay/client.py", "line": 30,
   "evidence": "requirements.md CAP-03: 'at most three attempts'; pay/client.py:30 MAX_TRIES = 5",
   "verdict": "real", "route": "patch"},
  {"lens": "acceptance", "summary": "Spec does not say whether timeouts are retried", "file": null, "line": null,
   "evidence": "requirements.md CAP-03 names only 'transient errors'; the diff retries on timeout too",
   "verdict": "probably-real", "route": "intent_gap"}
]}
```

Running `python3 scripts/triage.py findings.json` gives: two discarded `false` findings listed for a person to overrule, one `patch` (change the retry count to three), and one `intent_gap` (ask whether timeouts are transient). The `intent_gap` goes to the user as a question with both options stated; the `patch` goes to the implementer. Neither the script nor the agent chooses whether timeouts are retried.
