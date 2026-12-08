# Claim to evidence map

Use this table to choose the proof for a completion claim. Each row gives the proof to run, what does not count, and what to report when no proof is possible. Commands are placeholders: take the real command from the project's README, scripts or manifest, and check any tool's own `--help` before you rely on a flag.

## Contents

- Map by claim type
- Proof strength rules
- Reporting a claim that cannot be proven

## Map by claim type

| Claim | Proof to run | Counts as proof | Does not count |
| --- | --- | --- | --- |
| Tests pass | The project's full test command, run after the last edit | Exit code 0, the summary line showing the count that ran, zero failed, zero errored, skipped items explained | One test file; the test count from an earlier run; "no errors shown" without the exit code |
| Build is OK | The project's build command | Exit code 0 and the artefact it produced, where the project names one | Warnings-only output read as success; a build run in another directory or branch |
| Lint or type check is clean | The project's lint or type-check command | Exit code 0 with no reported findings | A linter run on changed files only, reported as the whole project |
| Bug is fixed | A test that failed before the fix and now passes, plus the full suite | The test failing on the old code and passing on the new code; the full suite exit code | A new test that passes both before and after the change; a manual check you did not repeat |
| Requirement is met | The behaviour the requirement names, exercised through the real entry point (command, request, UI step) | The observed output or response compared with the requirement's wording | A unit test of a helper the requirement does not mention; the code looking right when read |
| Deploy is live | The platform's status or version command, or a request to the live URL, compared with the commit you deployed | The deployed version identifier matching the commit, and the live response | "Deploy command exited 0" alone, because the deploy may queue, fail later or target another environment |
| Migration is applied | The migration tool's status command, then a read of the schema or data the migration changed | The status command listing the migration as applied and the changed schema or data present | The migrate command's exit code alone; a migration file existing in the repository |
| File exists | Listing or reading the file at its path | The file present at the path, with the content you claimed to have written | A file path mentioned in your plan; a file in a different directory with a similar name |
| Config or setting is in effect | Reading the setting from the running system, not from the file you edited | The effective value reported by the tool that uses it | The edited file alone, when an override or cache may apply |
| Performance or no regression | The benchmark or load command, before and after, on the same input | Both measurements with their conditions, and the difference | One measurement; a comparison across different machines or inputs |
| Sub-agent finished the task | The proof for the underlying claim, run by you | The same proof as any other claim | The sub-agent's report, its tone, or its list of files changed |

## Proof strength rules

- **Match the claim's scope.** "The suite passes" needs the suite. "The parser passes" needs the parser tests. Report the narrower claim when that is all you ran.
- **Prefer the check that could fail.** Choose the proof that would show the claim false if it were false. A check that always succeeds, such as a grep for a function name, is not proof of behaviour.
- **Use the live system for live claims.** A file or config on disk does not show what is running. Read the running state.
- **Check the environment.** Note which directory, branch, environment and data the proof ran against. A proof against a different environment is a different claim.
- **Keep the output.** Record the key lines, not only "passed". The person needs to see what was counted.

## Reporting a claim that cannot be proven

When no proof can run here (no credentials, no test environment, the command needs a yes from the user), do not claim the result. Write:

> Not verified: <claim>. Proof needed: <command or check>. Blocked by: <reason>.

Then ask for the missing thing in one message, or use your agent's structured question tool (for example `AskUserQuestion` in Claude Code or `AskQuestion` in Cursor) if the choice is between options. Do not substitute a weaker proof and present it as the stronger one.
