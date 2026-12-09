# Judging tests and auditing a suite

Read this when you want to know whether a test you wrote is worth keeping, or when the user asks to review, prune, tidy or speed up a test suite that already exists, especially one that grew quickly from generated tests.

## Contents

- The two-edit check
- Auditing a suite: change nothing
- Weak-test patterns
- Keep by risk, not by count
- Record what you give up
- Worked example

## The two-edit check

A test is worth its upkeep when it fails if the behaviour breaks and passes if only the internals change. Check both, by imagining or actually making two edits:

1. **Break the behaviour.** Return a wrong value, skip a side effect, apply it twice, drop a check. The test must fail. If it still passes, it proves nothing about that behaviour. Common causes: the expected value is computed by the code under test, the assertion is looser than the requirement, or the test builds the very data it then checks.
2. **Change only the internals.** Rename a private helper, split a function, reorder independent steps, swap a data structure, with every observable result unchanged. The test must still pass. If it fails, it is coupled to how the code is built, so every refactor breaks it even though no bug was introduced.

Keep a test that passes both checks. Rewrite or delete one that fails either. For a test that guards something serious, make the first edit for real and run the test; reading the code is not enough to know it would fail.

## Auditing a suite: change nothing

An audit produces a list. It does not delete, rewrite or merge anything. The user reads the list and approves changes, which are then a separate piece of work. Reason: a test removed by mistake leaves a gap nobody sees until the bug it guarded comes back.

- Run only the project's own test command, and respect any tests the project or user has excluded.
- For each test or group, write the wrong behaviour that would make it fail. A test with no answer is a candidate for the list.
- Measure before claiming a speed problem: which tests take the time, and which overlap.

## Weak-test patterns

| Pattern | How to spot it | What to propose |
| --- | --- | --- |
| Tautological | The expected value comes from the same function, constant or helper the code under test uses, so both sides move together | Take the expected value from the requirement or a worked example; delete if no independent value exists |
| Empty setup | A filtering or permission test runs on empty data, so "returns only mine" passes even if the code returns everything | Create one item that should be included and one that should not, and assert both |
| Fake unlike the real thing | A stub or fake behaves differently from the dependency it replaces, for example it raises on an error status where the real client returns a response object | Make the fake match the real behaviour, or check it once against the real dependency |
| Structure-sensitive | It asserts call order, private method calls, class names or internal counts | Assert the observable result the requirement names, or delete it |
| Overly broad error assertion | Any exception satisfies it, including one thrown by broken setup before the behaviour runs | Assert the specific error type, code or message callers rely on, and confirm the setup reaches the code under test |

Prefer tightening to deleting: when a weak test sits over a real risk, repairing it keeps the guard in place.

## Keep by risk, not by count

The number of tests says nothing about safety. Before judging individual tests, list the risks this suite must guard, in the project's own terms. Typical ones: one user reaching another user's data, permission checks, secrets appearing in logs, money and rounding, untrusted input, stored-data formats, and recovery after a crash without repeating a side effect.

- A test linked to one of those risks is kept or repaired, never simply dropped.
- Keep tests that caught a real bug. Check the history (`git log` on the test file, linked issues, reverts) rather than relying on memory.
- Justify a removal per group of tests, not per file.
- Before proposing to remove a unit test, check that a test at the public interface (for example a [golden case](golden-cases.md) for a command-line program) covers the same behaviour. If none does, propose adding that test first, so the behaviour is never left untested between the two steps.

## Record what you give up

Every proposed removal goes in a short ledger the user can read:

| Group | Proposal | Reason | Risk it touched | Still covered by | Left untested |
| --- | --- | --- | --- | --- | --- |
| `test_invoice_export_*` (six tests) | delete | structure-sensitive; behaviour covered by two golden cases | stored-data format | `export-two-invoices`, `export-empty` | column order when a field is blank |

Coverage given up outside the risk list is a decision for the user to make knowingly, so it is stated, not hidden. If the audit claims a speed-up, compare test count and suite wall time before and after the whole change.

## Worked example

A test asserts `price_with_tax(100) == 100 * (1 + TAX_RATE)`, importing `TAX_RATE` from the module under test. If someone sets the rate to the wrong value, both sides change and the test still passes, so the first edit shows it proves nothing about the rate. The audit lists it as tautological over the money risk and proposes a rewrite: take the rate from the requirement (say 10 per cent) and assert `price_with_tax(100) == 110`. Ledger line: rewrite, tautological, money, still covered by the rewritten test, left untested: rounding of fractional cents.
