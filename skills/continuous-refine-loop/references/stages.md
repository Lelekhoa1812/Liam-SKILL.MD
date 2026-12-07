# Stages of the refine loop

Read this before the first iteration. Each stage says what to do, when it is done, and what evidence to record. The journal script enforces the order and the skip rules; this file says what counts as real work at each stage.

## 1. Investigate

**Do:** read the code the goal touches, the failing output, the existing tests and the constraints in the goal contract. Reproduce the problem before theorising about it.
**Done when:** you can state the current behaviour and its cause, or name what you still do not know.
**Record:** the files and command output read, and the current behaviour in one sentence.

## 2. Design

**Do:** choose the smallest change that meets the acceptance checks. Name one alternative and say why it was not chosen. Note which files will change and which must not.
**Skip only when:** the change is a single obvious edit with no choice to make. Give the reason.
**Record:** the approach, the rejected alternative, and the files in scope.

## 3. Implement

**Do:** make the change. Keep to the design. If the design no longer fits what you found, record that in a new Design-level note in the summary rather than quietly changing direction.
**Record:** the files changed and the nature of each change.

## 4. Execute

**Do:** run the program the way a user or the acceptance check would: build it, start it, call the function, run the command, open the page. Execution proves the code runs, not that it is correct.
**Record:** the exact command and its exit status. A failed execution is a finding for Evaluate, not a reason to skip ahead.

## 5. Test

**Do:** run the automated test suite, and any check the goal names. Record counts and the names of failing tests.
**Record:** pass and fail counts and the failing test names. A test run that did not finish counts as a failed run.

## 6. Evaluate

**Do:** compare each acceptance check with what Execute and Test showed. Count every problem still present as a finding: a failing check, an error, an output that does not match the goal.
**Record:** `--findings` with the count, and the findings listed in the summary, one per line.

## 7. Audit

**Do:** review what the tests do not cover. Check, at minimum:
- correctness at boundaries: empty input, one item, the maximum size, and invalid input;
- security: input validation, authorisation on every new path, secrets kept out of logs and code;
- data: writes that cannot be undone, migrations, and changes to stored formats;
- concurrency and failure: retries, partial failure, timeouts and cleanup;
- compatibility: public interfaces, configuration and documented behaviour that changed.

**Record:** `--findings` with the count, and each finding with its location.

## 8. Repair

**Do:** fix each finding from Evaluate and Audit. Fix the cause, not the symptom. Add or update a test that fails before the fix where that is practical.
**Skip only when:** Evaluate and Audit both completed with zero findings. The script enforces this.
**Record:** each finding and the fix applied to it.

## 9. Refine

**Do:** remove what the repair made unnecessary: duplicated branches, unused parameters, names that no longer fit. Refine must not change behaviour. If a refinement changes behaviour, it is a repair and belongs in the next iteration.
**Skip only when:** there is nothing to tidy. Give the reason.
**Record:** what was simplified, or the reason for skipping.

## 10. Revalidate

**Do:** re-run everything from scratch in this iteration: the Execute command, the full Test suite, and every acceptance check. Do not rely on results from earlier iterations. Count the problems that remain open.
**Record:** `--acceptance pass` only when every acceptance check passed in this run; `--open-findings` with the remaining count; `--signature` with a short id of anything still failing, such as the failing test names. Pass `done` when the run completed, `failed` when it did not complete.

`decide` then answers:

- `complete`: the last Revalidate passed with no open findings.
- `continue`: start the next iteration at Investigate, using the open findings as the new starting facts.
- `stop_budget`: the iteration budget is used up without a pass.
- `stop_stalled`: the last iterations failed with the same signature. Change the approach or ask the user.
- `stop_requested`: the loop was stopped with a recorded reason.

## Worked example

Goal: the orders export returns every row for a filter with more than one page.

- **Iteration 1.** Investigate: `export_orders()` reads `LIMIT 500` and never follows the next page. Design: follow the cursor until it is empty; rejected: raising the limit, because it hides the bug and does not scale. Implement: `export.py` loops on the cursor. Execute: `python3 -m app export --filter open` exits 0. Test: 12 passed, 1 failed (`test_export_all_pages`). Evaluate: 1 finding (the failing check). Audit: 1 finding, no upper bound on the loop. Repair: added a page limit and a clear error. Refine: skipped, nothing to tidy. Revalidate: 13 passed, 1 open finding (the bound test), signature `test_export_all_pages`. `decide` → continue.
- **Iteration 2.** Investigate: the bound test expects 10,000 rows, and the code stops at 5,000. Design: set the limit from configuration. Implement, Execute, Test: 14 passed. Evaluate: 0 findings. Audit: 0 findings. Repair: skipped (both clean). Refine: removed a duplicated count query. Revalidate: 14 passed, 0 open findings. `decide` → complete.

The journal shows two iterations, the second with a passing Revalidate. The report to the user states that, and lists what was not verified (here: a real 50,000-row download, if it was not run).
