# Planning folder format

Read this before writing any planning file. `scripts/plan_check.py` reads these exact patterns, so keep the headings, the `Covers:` line, the `Status:` and `Verify:` lines and the question and decision markers as written.

## Layout

```
planning/<slug>/
  brief.md
  requirements.md
  design.md
  decisions.md
  questions.md
  epics/
    <epic-slug>.md
```

The folder can sit anywhere the team keeps planning. Use one folder per initiative.

## brief.md

Free-form markdown with these headings: `## Restated goal`, `## Problem`, `## Users`, `## Goals`, `## Non-goals`, `## Sources`, `## Size and risk`, and optionally `## Problem in standard terms`. The checker does not read this file's structure beyond requiring that it exists.

## requirements.md

Each capability is a level-3 heading with a stable ID, then a line with "shall".

```markdown
# Requirements

### CAP-01: Record approved scope
The system shall store each approved scope item with an approver and a date.
Limit: an item can be approved once; a second approval is refused with a message.

### CAP-02: Show scope changes
The system shall list every change to approved scope, oldest first.
```

Rules the checker applies:

- The ID is `CAP-` followed by at least two digits. IDs are unique.
- A requirement without a line containing "shall" is a concern.
- A requirement that no epic covers is a concern.

## design.md

Free-form markdown. Use a heading per shared decision and name the requirements it serves, for example `- Serves CAP-01, CAP-02`. Keep it to decisions several epics depend on.

## decisions.md

One decision per line, dated, newest last.

```markdown
# Decisions

- 2026-01-10: Scope items are append-only; corrections are new items that reference the old one.
- 2026-01-12: The approver is a user ID, not a name, so renames do not break history.
```

A line that starts with `- ` but does not begin with a date is a concern.

## questions.md

One question per line, with a state in square brackets. Add `blocking` when a story cannot be built until the question is answered.

```markdown
# Questions

- [open, blocking] Which region must hold the data?
- [open] Should exports include archived items?
- [answered] Who approves scope changes? The project lead, recorded 2026-01-11.
```

An open blocking question is a concern. A line that is not one of these forms is a concern.

## epics/<epic-slug>.md

```markdown
# Epic: Record approved scope

Covers: CAP-01

## Story S-scope-1: Save an approved item
Status: ready
Verify: approve an item in the UI, reload the page, and see it with its approver and date.

## Story S-scope-2: Refuse a second approval
Status: draft
Verify: approve the same item twice and see a message; the item keeps its first approval.
```

Rules the checker applies:

- The title is `# Epic: <title>`. A title containing " and " is a concern, because it often joins two capabilities.
- `Covers:` lists one or more requirement IDs, separated by commas, and nothing else. Every ID must exist in `requirements.md`.
- Each story heading is `## Story S-<epic>-<n>: <title>`. Story IDs are unique across the whole folder.
- Each story has exactly one `Status:` line with one of `draft`, `ready`, `built`, `done`.
- Each story has a non-empty `Verify:` line. This is an error when missing.
- An epic with more than 8 stories is a concern; split it.
- An epic with no stories is a concern.

## Verdicts

| Verdict | Exit code | Meaning |
| --- | --- | --- |
| PASS | 0 | No errors or warnings |
| CONCERNS | 1 | Warnings only: decide each one and record why it stays |
| FAIL | 3 | At least one error: fix before doing anything else |
| usage error | 2 | Bad arguments |

Run it with `--json` for a machine-readable report with `verdict`, `summary`, `errors` and `warnings`.
