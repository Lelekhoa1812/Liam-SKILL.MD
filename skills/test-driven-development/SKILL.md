---
name: test-driven-development
description: "Red-green-refactor for new behaviour: write one failing test for one behaviour through the public interface, confirm it fails for the right reason, write the minimum code that passes, refactor only on green, then repeat in vertical slices rather than writing all the tests first. Use when the user asks for TDD, test-driven development, test-first, red-green-refactor, or 'write the test first' for a feature, function, endpoint or behaviour that does not exist yet, or wants new behaviour built with tests driving the design. Also covers adding end-to-end or API tests to a feature that already works, golden (approval) cases, auditing a suite for weak tests, and characterisation tests before a rewrite or port. Do not use for a reported bug or regression (use bugfix-with-failing-test, which reproduces the report first), for broad QA, exploratory or security testing of a running system (use qa-tester), or for a behaviour-preserving refactor where existing tests already guard the code."
---

# Test-driven development

New behaviour is built in small loops: a test states what the code must do, the test fails, the code is written to pass it, and the code is then tidied while the test stays green. Each loop ends with a passing suite, so the project is never left in a state where nobody knows what works. The loop is also a design tool: a test written first has to call the code the way a caller would, which shows awkward interfaces before they are built.

Work in vertical slices. One behaviour, one test, one bit of code, repeated. The discipline is what makes the result trustworthy, so keep it even when the change looks trivial.

## When to use

- The user asks for TDD, test-first development, red-green-refactor, or a failing test before the code.
- The user asks for a new function, endpoint, command, rule or screen, and the behaviour does not exist yet.
- The user adds a behaviour to existing code and wants it specified by tests first.
- The user wants lasting end-to-end or API tests for a feature that already works. There is no red phase; follow [references/existing-feature-coverage.md](references/existing-feature-coverage.md).

Not for:

- **A reported bug or regression.** Use `bugfix-with-failing-test`. It starts from the reported failure and finds the root cause; this skill starts from a behaviour that is not there yet.
- **Broad or adversarial testing of a system that already works** (edge cases, load, accessibility, security). Use `qa-tester`.
- **Behaviour-preserving refactors.** The existing tests are the guard; add none unless coverage is missing, and then use a characterisation test, not a new red cycle. For a rewrite or a port, record the old code's behaviour first, as in [references/characterisation.md](references/characterisation.md).

## Before you start: find the test runner

1. Look for an existing test framework and command: a test directory, a `test` script in the project's manifest, a CI test step, or the framework's config file.
2. If there is one, use it. Put the new test beside its neighbours and follow their style.
3. If there is none, stop and say so. Do not invent a framework. Ask the user, with your agent's structured question tool (for example `AskUserQuestion` in Claude Code or `AskQuestion` in Cursor); if none exists, ask in chat: "This project has no test runner. Shall I add the standard one for this language, or do you want to name one?" Why: a framework chosen by the agent changes the project's dependencies, which is the user's decision.
4. Only proceed without a runner if the user chooses a fallback. In that case, write a small script that exits non-zero while the behaviour is missing, and use it as the test command.

## Workflow

1. **List the behaviours.** Write the requested behaviours as a short ordered list in your reply, each as one sentence a caller would care about. Start with the smallest one that gives a visible result. Why: the list is what stops you from writing the whole feature in one go.
2. **Red: write one test.** Write one test through the public interface (the function, endpoint or command a caller uses). Assert the observable result. If the module or function does not exist, create an empty stub first, so the failure is an assertion or a missing method rather than an import error. Why: an import error tells you nothing about the behaviour.
3. **Run it and read the failure.** Run only the new test first, then the suite. Record the failure output: the assertion, the missing method, or the wrong value. If you use `scripts/redgreen.py`, run its `red` phase; it records the log and refuses a pass, a run with no tests, and import or name errors.
4. **Confirm the right reason.** The failure must say the behaviour is absent or wrong. These are wrong reasons, so fix the test and run again: a syntax error, a misspelt import, a fixture that cannot load, a test that passes already, a test that asserts nothing. Name the kind of failure you saw in the report: an assertion failing on the wrong or missing value is the strongest red; a missing-method or compile error shows only that the code does not exist yet, so follow it with a run where the assertion itself fails. A test that would also pass against an empty implementation (a stub returning nothing, `None` or an empty list) is not red evidence, however it failed first: change the example so an empty answer is wrong.
5. **Green: write the minimum.** Write only enough code to pass the tests that exist. A constant is acceptable for the first example; the next example forces the general version. Why: code written beyond what a test asks for is code no test checks.
6. **Run and confirm green.** Run the new test, then the full suite. If you use the script, run its `green` phase with the same command. Why: a new test passing does not prove you broke nothing.
7. **Refactor, only on green.** Remove duplication, rename, and reshape the code. Keep the behaviour the same and run the tests after each change. Do not add behaviour during a refactor. Why: if a refactor and a behaviour change land together, a failing test cannot tell you which one caused it.
8. **Repeat** from step 2 with the next behaviour on the list. Stop when the list is done, and report.
9. **Report.** Give the behaviour list with each one's status, the red failure for each (one line each is enough), the commands run with their results, and what was not tested. See the worked example in [references/worked-example.md](references/worked-example.md) for the shape of a complete cycle.

## Rules

- **One behaviour per cycle.** Why: when a test fails, you know which change caused it. Two behaviours in one cycle leave you guessing.
- **Vertical slices, not horizontal layers.** Do not write all the tests first and then all the code, and do not build the data layer for every feature before the interface that uses it. Why: tests written in bulk describe the code you imagined, not the behaviour a caller sees, and layer-first work gives no working result until the end. Each slice should end with something a caller can run.
- **Test through the public interface.** Call the function, endpoint or command as its user does, and assert on returned values, responses or observable state. Why: a test that reads private fields or checks which internal helper was called breaks when you refactor, even though the behaviour is unchanged. Tests that break on refactors teach people to stop running them.
- **Mock only at system boundaries.** Replace things the test does not own and cannot run cheaply: network calls to other services, payment or email providers, the clock, randomness, and the filesystem or database when they are external. Use real code for everything inside the project. Why: a mock of an internal collaborator records how the code calls it today, so the test fails when the internals change and passes when they break. The test-double article in [references/sources.md](references/sources.md) describes the same trade-off between testing outcomes and testing calls.
- **Never write production code without a failing test.** The one exception is a throwaway spike to learn an API; delete it when the spike ends and start the cycle again from a red test. Why: code written first is rarely tested afterwards, and a test written after the code tends to assert whatever the code does, bug included.
- **Do not weaken a test to get green.** Do not change the expected value to match the output, and do not add `skip` or disable the test. If you believe the expectation is wrong, say so in the report with the reason. Why: a test that is changed to match the code stops checking the requirement.
- **Judge each test by two edits.** Break the behaviour and the test must fail; change only the internals and it must still pass. Why: a test that survives a broken behaviour proves nothing, and one that fails on a harmless refactor gets deleted or ignored. Details and the weak-test patterns are in [references/suite-audit.md](references/suite-audit.md).
- **Refactor only on green.** Why: refactoring a red suite mixes two kinds of change and hides the failing one.
- **Keep the cycle fast.** Run the new test on every change and the full suite at each slice's end. If the suite is too slow for that, say so in the report rather than skipping runs. Why: a long wait invites skipping the red step.
- **Report the gap honestly.** Name the behaviours not covered, the boundaries mocked, and any step skipped. Why: green tests cover only what they assert.

## Rationalisations

These are the reasons people give for skipping the cycle. Each one is answered in the right-hand column.

| Rationalisation | Rebuttal |
| --- | --- |
| "It is too simple to test." | Simple code is the cheapest to test, and the test takes a minute. If it is truly trivial, the test passes first time and costs little. A trivial behaviour that later breaks is the one nobody thought to check. |
| "I will add the tests after the code works." | A test written after the code tends to check what the code does, bugs included. Writing it first is what makes it check the requirement. If you must write code first, delete it and start from a red test. |
| "I know it works; I just tried it in the console." | A console check is a single run you cannot repeat. The test is the same check, kept, and run on every later change. |
| "Writing all the tests first is more efficient." | Bulk tests are written against imagined code and usually need rewriting when the first real behaviour shows the design. One slice at a time is less rework. |
| "The test would just mock everything, so it proves nothing." | Mock the boundaries and test the rest for real. If the test needs to mock your own classes to run, the design is coupled; that is a finding, not a reason to skip the test. |
| "The red step is pointless here; the test obviously fails." | Obvious failures can still pass for the wrong reason, for example an import error that hides a typo, or a test that never runs. Read the failure. It takes seconds and it is the only proof the test can fail. |
| "I'll make it pass with a quick hack and clean it up later." | The hack is green, so nothing forces the clean-up. Write the next example in the same slice so the general version is required, then refactor on green. |
| "This is a bug, but I'll just add the feature test." | A reported bug starts from the reproduced failure. Use `bugfix-with-failing-test`, so the test pins the report, not a guess about it. |

## Worked example

Feature: a cart total. Slice 1 is "an empty cart totals zero". The red test calls `Cart().total()` and asserts `0`; the recorded failure is `AttributeError: 'Cart' object has no attribute 'total'`, which is the right reason. The green step returns `0`. Slice 2 adds two items and asserts the sum of 7; that test fails until `add` and a real `total` exist, and the constant from slice 1 is no longer enough. The full walkthrough, with the commands and log lines, is in [references/worked-example.md](references/worked-example.md).

## Recording evidence with the script

[scripts/redgreen.py](scripts/redgreen.py) runs one test command around a change and writes the evidence. It uses only the standard library and runs the command without a shell, with a timeout.

```text
python3 <skill-folder>/scripts/redgreen.py red   --out <evidence-dir> -- <test-command> [args...]
# make the minimal change
python3 <skill-folder>/scripts/redgreen.py green --out <evidence-dir> -- <test-command> [args...]
```

- `red` must fail, and must not fail for a syntax, import or name reason, and must run at least one test.
- `green` must use the same argv, must exit 0, and must run at least one test.
- Exit codes: 0 gate passed, 1 gate failed (the reason is printed), 2 usage error, 3 timeout.
- It runs the test command you give it, with your permissions. Use it only for test commands you would run anyway.
- Run `redgreen.py --help` before first use; it is the authority on options.

The script checks the shape of the evidence. It cannot tell that the test asserts the right thing. Read the failure yourself.

## References

- [references/worked-example.md](references/worked-example.md): read this when you want a complete red-green cycle with real command output, or need to check how big a slice should be.
- [references/golden-cases.md](references/golden-cases.md): read this when the behaviour is a program's output (stdout, stderr, exit code, written files) and you want one case folder per behaviour, masks for volatile values and rules for updating expected files.
- [references/suite-audit.md](references/suite-audit.md): read this to judge whether a test is worth keeping, or when asked to review, prune or speed up an existing suite. The audit changes nothing; it lists weak tests, keeps tests by risk and records what coverage would be given up.
- [references/characterisation.md](references/characterisation.md): read this before rewriting or porting code that has few tests: agree what counts as equal, record from the outside with side effects in a sandbox, replay the original first, then move one unit at a time.
- [references/existing-feature-coverage.md](references/existing-feature-coverage.md): read this when the feature already works and the user wants lasting end-to-end or API tests for it: use the project's harness, pick journeys by risk, assert on outcomes, prove each test can fail and is stable before merging.
- [references/sources.md](references/sources.md): read this when you need the basis for the cycle, the test-double rule or the classicist and mockist trade-off, or want to check a claim in this skill.

## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
