---
name: bugfix-with-failing-test
description: Fix a reported bug by reproducing it, writing a test that fails for the reported reason, finding the root cause, making the smallest fix at that cause, and checking sibling callers. Use when the user says "fix this bug", "it's broken", "it doesn't work", "does not work", "not working", "this throws", "it crashes", "regression", "broke after the last change", "wrong output", "returns the wrong value", "fails in CI", "flaky test", "write a failing test first", "add a regression test", or pastes an error, stack trace or bug report. Also use when a bug cannot be reproduced, so the agent gathers exact steps instead of guessing. Do not use for new features, refactors, style changes, dependency upgrades, or questions about how code works.
---

# Bugfix with failing test

A fix without a failing test proves nothing. The test is the evidence that the bug is what you think it is, and that your change is what made it go away. Reported symptoms are often not the cause, so the work is to reproduce first, find the cause second, and fix once at that cause.

## When to use

- A user reports wrong output, an exception, a crash, a hang or a regression.
- The user pastes an error message or stack trace and asks for a fix.
- The user asks for a test-first fix.

Not for: new features, refactors, formatting, upgrading a dependency (use `dependency-upgrade-safety`), or explaining code that works.

## Workflow

1. **Reproduce.** Run the reported steps, or the smallest version of them, and record the exact observed result: error text, status code, wrong value. Why: you cannot prove a fix for a bug you have not seen. If the bug does not reproduce, stop and follow "When the bug cannot be reproduced" below.
2. **Write a failing test for the reported reason.** Use the project's existing test framework and place the test beside its neighbours. Assert the behaviour the user expects. Run it with `<test-command> <test-path>`.
   **Cover every route to the bug, not only the reported one.** List the ways the faulty code can be reached: each state of a feature flag or setting that changes the path, each environment or mode (sandbox and live, cached and fresh, sync and async), and each entry point (API, command line, background job, import). Write the test so it runs on every route, for example as a parameterised test over the flag states, and confirm it fails on each route that has the bug. Why: a test that runs only the reported route goes green when that route is fixed, while the same fault stays live on the route nobody tried.
3. **Confirm it fails for the reported reason.** Read the failure message. It must show the same wrong value or error as the report. A failure caused by a missing import, a typo, or a bad fixture is not a valid "fails before" result. Why: a test that fails for another reason will also pass after an unrelated change, so it proves nothing about the bug.
4. **Find the root cause.** Ask "why" until the answer is a rule or a missing check that you can state in one sentence. Why: fixing the symptom leaves the next input that reaches the same gap. Worked example below.
5. **Make the smallest fix at the cause.** Change the shared function once, not each caller. Do not tidy unrelated code in the same change. Keep the diff to what the test needs.
6. **Prove it.** Run the new test and confirm it passes. Run the broader suite with `<test-command>` (or the project's full check) to catch regressions. Re-run the reproduction from step 1 and confirm the correct result.
7. **Check sibling callers.** Search for other callers of the changed code path, for example `grep -rn "<function-name>" <source-dir>`. For each caller, decide: already correct, fixed by this change, or a separate bug to report. Add a test for a sibling only when that sibling is really affected.
8. **Report.** State what was reproduced, the root cause in one sentence, the fix, the test, the commands run with their results, and what was not verified.

## When the bug cannot be reproduced

- Say so plainly: "I could not reproduce this with the steps given."
- Do not guess a fix. A speculative change that makes the report go away proves nothing and can hide the real cause.
- Gather what is needed to reproduce: exact steps, input data (with personal or secret values removed), environment (operating system, runtime and dependency versions, configuration), timestamps, relevant logs, and how often it happens (always, or intermittently).
- Add temporary diagnostic logging only when it is harmless and you will remove it afterwards. Say so in the report.
- For intermittent failures, record the conditions you saw. Do not add sleeps or retries as a "fix"; they hide ordering bugs.
- If your agent has a structured question tool (for example `AskUserQuestion`), use it for the missing details; otherwise ask one consolidated question in chat.

## Worked example

Report: "The total shows -$2.00 when a $5 coupon is applied to a $3 cart."

1. **Reproduce.** Add an item priced at $3.00, apply coupon `SAVE5` (amount 5.00), and read the total. It shows -2.00.
2. **Failing test.** Expected behaviour: a discount cannot make the total negative.

   ```python
   def test_coupon_larger_than_cart_total_is_clamped_to_zero():
       cart = Cart(items=[Item(price=3.00)])
       cart.apply_coupon(Coupon(amount=5.00))
       assert cart.total() == 0.00
   ```

3. **Confirm the reason.** `<test-command> tests/test_cart.py` fails with `AssertionError: -2.0 != 0.0`. That matches the report, so the test is valid. (An `ImportError` here would not be.)
4. **Root cause.** Why is the total negative? `total()` subtracts the coupon from the subtotal. Why is nothing stopping that? No rule limits a discount to the amount it applies to. The rule is: a discount never exceeds the subtotal it reduces.
5. **Smallest fix.** Clamp once in `Cart.total()`, which every caller uses:

   ```python
   def total(self):
       return max(0.00, self.subtotal() - self.discount)
   ```

6. **Prove it.** The new test passes. The full suite passes. Re-running the reproduction shows 0.00.
7. **Sibling callers.** `grep -rn "discount" src/` finds `invoice.py`, which computes `subtotal() - discount` itself and so still shows a negative amount on invoices. That is the same bug on a second path. Change it to call `cart.total()` and add a test for the invoice path. A receipt-email template that only displays `total()` needs no change.
8. **Report.** Root cause: no clamp on discounts. Fix: `Cart.total()` clamps at zero; `invoice.py` now uses it. Tests: the new cart test and an invoice test, both failing before and passing after. Not verified: the refund path, which was not in the report and was not read.

## Rules

- **Write the test before the fix.** Why: a test written after the fix tends to assert whatever the fixed code does, so it can pass on the bug as well.
- **Confirm the failure matches the report.** Why: the wrong failure gives false confidence that the bug is covered.
- **Stop "why" at a rule or a missing check.** Why: a cause like "bad input" is not actionable; "the schema accepts empty strings and nothing rejects them" is.
- **Test every route that reaches the bug.** Why: the report names the route the user happened to take. A fix proven on that route alone can leave the same fault on a flag state, environment or entry point the test never ran.
- **Fix the shared cause once.** Why: one guard in the shared function is a smaller diff than one guard per caller, and a per-path patch leaves sibling callers broken. See `lean-engineering` for the smallest-correct-change rules.
- **Do not weaken the test to pass.** Do not change the expected value to match the output, and do not add `skip` or `xfail`. If you believe the expected value was wrong, say so in the report with the reason.
- **Keep the test.** It is the regression guard. If the project has no test framework, write a small script that exits non-zero while the bug is present, and run it the same way.
- **Do not bundle unrelated bugs.** Why: a reviewer cannot judge two fixes in one diff. Report the other bug separately.
- **Report what was not verified.** Why: a green test run feels like proof, but it covers only the paths the test exercises.

## Related skills

`lean-engineering` (smallest correct fix). For explaining the root cause in a code comment, see `comment-insight`.

## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
