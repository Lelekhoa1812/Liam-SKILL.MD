# Reproduce before explaining a defect

Read this when the question is "why does X happen" about a bug, rather than "how does X work". An explanation of a bug you have not seen is often a correct explanation of a different bug: the trace found a path that could produce the symptom, not the path that did.

## Steps

1. **Write down the symptom exactly** as reported: input, expected result, actual result, where it was seen, and the revision or release. Keep the user's words apart from your interpretation.
2. **Pin what changes the result**: revision, configuration and feature flags, data or fixture, environment, and timing or concurrency if they matter.
3. **Find the supported way to run it**: the project's own test runner and scripts. Check what the command really selected; a green run that collected zero tests, or skipped the one you meant, is not a reproduction.
4. **Make the smallest reproduction you can** in a local or disposable environment: an existing test, a new failing test, a script, or one request. Remove one factor at a time and re-run after each; if the symptom disappears, keep the last version that still showed it.
5. **Trace backwards from the first wrong value.** Follow the bad state to the first place it was produced, not the place it was noticed. A fix at the consumer hides the symptom and leaves the producer writing bad data.
6. **Mark the explanation.** With a reproduction, the decisive steps are `[run]`. Without one, label the whole explanation source-derived (`[read]` and `[inferred]`), say why it could not be reproduced, and name the observation that would confirm it.

## When to hand over

- The failure is intermittent, environment-specific, or the first two explanations did not hold up: use [systematic-debugging](../../systematic-debugging/SKILL.md). It keeps a hypothesis ledger and narrows with bisection; this skill gives it the path to work on.
- The cause is confirmed and the next step is the fix and its regression test: use the project's bug-fix flow, or [bugfix-with-failing-test](../../bugfix-with-failing-test/SKILL.md).

## Safety

Never reproduce by replaying a destructive write, a payment, an email send or a production incident. Use synthetic data that keeps the failing property. Running anything against shared or production systems needs the user's explicit yes; ask with your agent's structured question tool (for example `AskUserQuestion` in Claude Code or `AskQuestion` in Cursor), or in chat if there is none.
