# Shapes and targets by form

Read this when writing or editing one of these forms. Targets are word counts for the prose, excluding code blocks, tables of results and required template fields. They are targets, not caps: go over when the reader needs more to decide, and never drop a fact, caveat or link to get under.

## Chat reply with a result (under 100 words)

1. First line: the answer or the outcome ("Done: the migration ran on staging; 3 of 412 tests fail.").
2. Then only what the reader needs next: what changed, what is left, what they must decide.
3. At most one question, at the end.

Leave out the steps the reader watched, the tools you used and the options you dropped. No headings.

## Status update (50 to 150 words)

```text
<State in one line: on track / at risk / blocked, and the headline result>
Done: <what changed since last update, with numbers>
Risk or blocker: <what, and what would clear it>
Next: <what happens next, and by when>
Need from you: <the decision or input, or "nothing">
```

Drop a line that has nothing to say rather than writing "N/A". Keep every number and date from the source.

## Issue (under 150 words, plus reproduction steps)

- Bug: one-line problem, numbered steps to reproduce, expected result, actual result (with the exact error text in a code block), version and environment.
- Feature request: what a user can do afterwards, in one line; why it matters; acceptance criteria as a short list.

## Pull request body (under 200 words outside template fields)

The structure of a pull request (sections, sizing, review) belongs to pr-review-and-description. For the prose inside it:

- First line: what changes for a user or caller.
- Say what was tested and what was not, with the command or check. "Not tested on Windows" stays even when it makes the PR look less finished.
- Link logs and long output rather than pasting them.
- Do not repeat the diff, the commit list or the CI results the page already shows.

## Commit body (0 to 5 short lines)

The subject line format and attribution rules belong to git-commit-hygiene. For the body:

- Say why the change was needed and anything surprising about how; the diff already shows what.
- Wrap at 72 characters. Leave a blank line after the subject.
- Skip the body when the subject says it all.

## README section (100 to 300 words, plus code blocks)

- Open with one sentence on what the project does and who it is for.
- Quick start: the fewest steps to a working result, each a command the reader can copy, with the expected output when it helps.
- Each later section answers one question a new user has ("How do I configure X?"). Put the question's answer in the first sentence.
- Every command in a code block runs as written. Mark placeholders clearly: `<project>`.
- Link to deeper docs instead of growing the README.

## How-to page (one task per page)

- Title as the task: "Rotate the signing key".
- Before you start: prerequisites as a short list.
- Numbered steps, one action each, in imperative mood. Show the expected result after any step where the reader could go wrong.
- What to do if it fails, at the end.

## Reference page

- Complete and consistent over short: every option, its type, its default and one example.
- Same order and the same fields for every entry, so a reader can scan.
