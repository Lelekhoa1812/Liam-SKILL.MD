# Adding end-to-end and API tests to a feature that already works

Read this when the behaviour already exists and the user wants lasting automated coverage for it: "add e2e tests for checkout", "we have no API tests for the orders service", "cover this flow before we refactor it". There is no red phase here, because the code is already there. The job is tests that would fail if the feature broke, and that stay green while it works.

## 1. Use the project's harness

Find the existing end-to-end or API test setup (its folder, config file, CI job and helpers for login, seed data and clean-up) and write the new tests beside the existing ones, in their style. If there is no harness for this layer, stop and ask, as in the SKILL.md runner rules. Adding a browser driver or an HTTP test framework is a dependency decision that belongs to the user.

## 2. Pick the journeys by risk

List the feature's journeys and choose the few whose failure would hurt most: money, data loss, sign-in, the main path a user takes every day. Then add one or two failure paths a user really hits, such as a declined card, an expired session or a validation error. Ten broad journeys catch more than a hundred narrow checks of the same screen. Leave edge-case breadth to unit tests and to `qa-tester`.

## 3. Test through the edge, assert on outcomes

- Drive the feature the way a user or client does: the browser, the public API, the CLI. Do not reach into internals.
- Assert on what the user gets: the confirmation shown, the response body and status, the row that now exists. Asserting only that a call was made proves nothing about the outcome.
- Select page elements by role, label or a test id meant for tests, not by CSS layout classes, which change with every restyle.

## 4. Make every test independent and repeatable

- Each test creates the data it needs, through the API or a seed helper, and cleans up after itself, or runs against a database reset per test. A test that depends on another test's leftovers fails when run alone or in parallel.
- Wait for a condition, never for a fixed time. Fixed sleeps are the most common source of flaky end-to-end tests: too short on a slow CI machine and too long everywhere else.
- Control time, randomness and outside services where the harness allows (a fake clock, a fixed seed, a stubbed payment provider in test mode).

## 5. Prove each test can fail

A test that has never failed may be asserting nothing. For each new test, break the behaviour briefly: comment out the line that saves the order, return the wrong status, or change the expected value. Run the test, see it fail for the right reason, then restore the code. Record the command and the failure message.

## 6. Prove it is stable, then wire it in

Run each new test several times in a row (five is a sensible minimum), and once in parallel with the rest of the suite if the suite runs in parallel. Any failure in those runs is a flaky test: fix it before merging. A flaky test teaches the team to ignore red builds. Then confirm the tests run in CI on the branch, and report what they cover and what they deliberately do not.
