---
name: verification-before-completion
description: Stops an agent from claiming work is done, fixed, passing, deployed, migrated or ready until a command run in this session proves it. Before any completion claim, name the command that proves it, run it in full, read the whole output and exit code, compare the result with the claim, then report the claim with the evidence and what was not verified. Use when you are about to say "done", "fixed", "all tests pass", "it builds", "should work", "looks good", "ready to merge" or "deployed", when a sub-agent or an earlier run reports success, or when the user asks "did it actually work", "prove it" or "verify before we ship". Not for a broad QA or stress pass (use qa-tester), for scoring an agent's code or site readiness (use agentic-verifier), or for reproducing and fixing a reported bug (use bugfix-with-failing-test).
---

# Verification before completion

A completion claim is a prediction until a command run in this session shows it. Most false "done" reports come from the same few habits: relying on a run that happened before the last edit, running a subset and reporting the whole, trusting a sub-agent's summary, or writing "should work" in place of a result. This skill closes those gaps with one gate that runs before every claim.

## When to use

- You are about to tell the user that something is done, fixed, passing, built, deployed, migrated or ready.
- A sub-agent, a tool or an earlier session reports success. Check it before you repeat it.
- The user asks whether something really works, or asks for proof before a release or merge.
- Do not use when no completion is claimed: explaining a plan, answering "how would I test this", or writing a test for code you have not yet changed.

## The gate

Run these five steps for each claim. Skipping one is how a false claim gets through.

1. **Identify.** Name the claim in one sentence and the command that proves it. Use [references/claim-evidence-map.md](references/claim-evidence-map.md) to pick the proof for the claim type. If the project has no command for the claim, say so and report the claim as not verified.
2. **Run.** Run the full command now, after your last edit. A run from before an edit proves the older code, not the code you are describing.
3. **Read.** Read the whole output and the exit code. Look for skipped, errored, xfailed or collected-but-not-run items. A summary line you have not read is not evidence.
4. **Compare.** Check that the output matches the claim word for word. "All tests pass" needs zero failures and the count of tests that ran. "Builds" needs a zero exit code from the build command, not a build that printed warnings.
5. **Claim.** State the result with its evidence: the command, the exit code and the key line. Then list what was not verified.

Recording: for a task with several claims, or when the user wants an audit trail, log each run and claim with `scripts/evidence.py` (see [Optional evidence log](#optional-evidence-log)). Logging does not replace reading the output.

## Rules

- **Run the full proof, or say it was partial.** Running one test file and reporting "the suite passes" reports a partial run as a full one. Report what ran: "ran `tests/parser`, 14 passed; full suite not run". The reason: the person reads "passes" as "everything passes".
- **A test that cannot fail is not evidence.** A test that greps the source text, asserts only on a mock being called, or asserts something that is always true proves nothing about behaviour. If the only coverage for a claim is like that, the gap is one request: add one real test that would fail without the change. Say so in the report rather than counting the weak test.
- **Search before saying nothing covers it.** Before you claim "no test covers this", search the repository for the symbol, the route or the error text. The reason: a claim of absence is also a claim, and it is often false.
- **A sub-agent's "done" is a claim to check.** Run the proof yourself, or read the sub-agent's output and rerun its command. The reason: agents report success for work they did not finish, and their output is not in your session.
- **Stale runs are not evidence.** Any edit after a run makes that run stale. Rerun before the claim.
- **Report failures first and as they are.** A failing run goes into the report with its key output, before any other claim. Do not change an expectation, skip a test or weaken an assertion to make a run pass, unless the user asked for that change and you say so.
- **Replace red-flag phrases with a run or a "not verified".** "Should work", "probably", "looks good", "seems fine", "I'm confident", "the change should fix it" each mark a claim made without a run. Either run the proof and state its result, or write "not verified: <what is missing>".
- **Get a yes before a proof that changes things.** Some proofs deploy, migrate data, send messages or call paid services. Ask the user first, using your agent's structured question tool (for example `AskUserQuestion` in Claude Code or `AskQuestion` in Cursor); if none exists, ask in chat. Prefer a read-only proof when one exists, such as a status command or a version check of the live site. The reason: a verification step should not change the system it is checking.
- **Never invent the command.** Take the test, build or status command from the project's README, scripts or manifest, or check the tool's `--help`. If you cannot find one, say so.

## Worked example

The user asks: "Fix the date parsing bug and confirm the suite is green."

After the fix, the agent runs only the parser test file. It passes. The wrong report is "Fixed. The suite passes." The file was the only thing run, so the claim is wider than the evidence.

The right sequence: identify the claim ("the suite is green") and its proof (the project's full test command). Run it after the edit. Read the output: the exit code is 0, and the summary shows the count with zero failures and no skipped tests. Then report:

> Fixed the date parsing bug. Ran the full suite after the change with `<project test command>`: exit 0, all tests passed, 0 failed, 0 skipped. Not verified: the deployed service, which I did not run against.

The bracketed command is a placeholder. Use the real command from the project.

## When not to use this skill

- A broad QA pass, stress, load, security or cross-browser testing of a release. Use `qa-tester`, which runs its own verifier pass.
- Scoring a public site for agent readiness, or checking agent or LLM code for unbounded loops and unsafe tools. Use `agentic-verifier`.
- Reproducing a reported bug with a failing test, then fixing its root cause. Use `bugfix-with-failing-test`. This skill runs afterwards, to check the claim that the bug is fixed.
- Review-and-fix loops over a diff. Use `code-review-fix-discipline`.

## Optional evidence log

`scripts/evidence.py` (standard library only) keeps a JSON Lines log of runs and claims in a path you name with `--out`. It writes nothing else.

- `python3 scripts/evidence.py run --out <log> --claim "<claim>" --kind tests --scope full -- <command> [args]` runs the command and records its exit code and the last lines of output.
- `python3 scripts/evidence.py claim --out <log> --text "<claim>" --status verified --run R1` records a claim. It refuses `verified` unless every cited run is a full run that exited 0.
- `python3 scripts/evidence.py table --out <log>` prints the claims, re-checks every verified row and exits 3 if the log is inconsistent.

Run `python3 scripts/evidence.py --help` for the exit codes. The script checks that a run was recorded and passed. It does not check that the command tests the right thing; that still needs your reading and the rules above.

## References

- [references/claim-evidence-map.md](references/claim-evidence-map.md): read when choosing the command that proves a claim type, or when a proof seems too weak to count.
- [references/sources.md](references/sources.md): read when you need where these rules came from and how sure each one is.

## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
