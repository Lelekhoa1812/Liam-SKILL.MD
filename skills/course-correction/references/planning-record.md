# Recording a change in the planning folder

Read this before you edit any file in a project-planner folder. It explains how to record a decision, a question, a status change and a retired requirement so that project-planner's checker still passes, and how to run `impact.py`.

## Contents

- [What the checker reads](#what-the-checker-reads)
- [Recording a decision](#recording-a-decision)
- [Recording a question](#recording-a-question)
- [Changing a story status](#changing-a-story-status)
- [Adding a requirement](#adding-a-requirement)
- [Retiring a requirement](#retiring-a-requirement)
- [Where the change record goes](#where-the-change-record-goes)
- [Running impact.py](#running-impactpy)
- [Running the checker and reading the verdict](#running-the-checker-and-reading-the-verdict)

## What the checker reads

The checker is `scripts/plan_check.py` in the project-planner skill. It reads these files and nothing else for structure:

- `requirements.md`: `### CAP-nn:` headings, each with a line containing "shall".
- `epics/*.md`: only the files directly in `epics/`. Each must be an epic, with a `# Epic:` title, a `Covers:` line, and `## Story S-<epic>-<n>:` sections each with one `Status:` and one `Verify:` line.
- `decisions.md`: any line that begins `- ` must begin `- YYYY-MM-DD:`.
- `questions.md`: any line that begins `- ` must be `- [open] ...`, `- [open, blocking] ...` or `- [answered] ...`.
- Every `.md` file under the folder, including subfolders: only checked for a home-directory path.

Anything else in the folder is ignored. That is why a change record can live in `changes/` without affecting the verdict, but a record placed in `epics/` would fail the check.

## Recording a decision

Add a line to `decisions.md`, newest last:

```markdown
- 2026-12-10: Scope changes are shown oldest first and newest first in two views.
```

Rules:

- Start the line with `- `, then the date as `YYYY-MM-DD`, a colon and a space, then the decision in one sentence. A line that starts with `- ` but has no date draws a checker warning on every later run.
- Use the date the decision was approved, not the date you wrote it. If the user approved it on 2026-12-10, write 2026-12-10.
- Do not edit or delete an old decision line. Add a new line that supersedes it and say so: "Supersedes 2026-01-12 on approver format."

Why: the next session treats written decisions as settled. An edited old line hides that the decision changed, and the next session may act on the wrong version.

## Recording a question

Add a line to `questions.md` in one of the three forms the checker accepts:

```markdown
- [open, blocking] Which region must hold the new view's cache?
- [open] Should the newest-first view show archived items?
- [answered] Who approves the new ordering? The project lead, recorded 2026-12-10.
```

Why the exact form matters: a line that starts `- ` but has no `[open]` or `[answered]` tag draws a warning. An open blocking question draws a warning too, by design. It keeps the stories it blocks in `draft` until someone answers it.

Set a question to `answered` only when the user has answered it. Record who answered and when, as in the third example.

## Changing a story status

Each story has exactly one `Status:` line. The allowed values are `draft`, `ready`, `built` and `done`.

| Change | Who may make it | When |
| --- | --- | --- |
| `draft` to `ready` | The planner, after the details are settled | Once no open blocking question touches the story |
| `ready` to `built` | The implementer | When the code is written and the tests pass |
| `built` to `draft` | The planner, through an approved change record | When the approved option changes the story |
| `built` or `ready` to `done` | A person, after running the `Verify:` step | Never by the agent alone |

Reopening a built story to `draft` is a moderate change. Record it in the change record and in `decisions.md`, and do not change the code until the user has approved the reopening.

## Adding a requirement

Add a heading with the next free number. Never reuse a retired number.

```markdown
### CAP-03: Show newest changes first
The system shall list the approved scope changes with the newest first on a second view.
```

The checker needs the word "shall" on a line under the heading, or it warns. Add an epic, or extend an existing epic's `Covers:` line, so the requirement is covered. An uncovered requirement draws a warning until it is covered or retired.

## Retiring a requirement

Do not delete the heading and do not renumber the rest. Mark it in the heading and say why in the line beneath:

```markdown
### CAP-02: Show scope changes (retired 2026-12-10)
Retired by the decision of 2026-12-10: replaced by CAP-03. The ID stays so old references resolve.
```

The checker still counts a retired requirement, so if no epic covers it, it draws the warning "not covered by any epic". Record that warning in the change record as accepted, with the reason "retired, see decision of 2026-12-10". This is a known limit of the checker, and the record is where the reason lives.

Why keep the ID: `impact.py`, `decisions.md` and past change records all name it. Renumbering breaks every one of those references silently.

## Where the change record goes

Put each change record in `changes/`, named `CR-<yyyy-mm-dd>-<n>-<short-slug>.md`, for example `changes/CR-2026-12-10-1-newest-first.md`. Create the folder if it does not exist.

The checker ignores `changes/` apart from the home-path check. `impact.py` lists each record that names an ID under "Other references", which is correct: the record is part of the history of that ID.

## Running impact.py

```bash
python3 <skill-folder>/scripts/impact.py <planning-folder> CAP-02
python3 <skill-folder>/scripts/impact.py <planning-folder> S-scope-3 --json
```

Read the output this way:

- **Defined**: where the ID is a heading. If it says "not found", check the spelling. The script exits 1 when the ID is neither defined nor named anywhere.
- **Covered by** or **Owning epic**: the epics that carry the requirement or hold the story.
- **Stories to re-check**: every story in a covering epic, plus any story whose text names the ID. Read each `Verify:` line before deciding.
- **Built or done**: stories to reopen only through the change record.
- **Other references**: decision lines, questions, design notes and change records that name the ID.

Exit codes: 0 for found, 1 for not found anywhere, 2 for a bad ID format, 3 when the folder is not a planning folder (it needs `requirements.md` and `epics/`). The script writes no files.

## Running the checker and reading the verdict

```bash
python3 <project-planner-skill-folder>/scripts/plan_check.py <planning-folder>
```

- **PASS** (exit 0): record the date in the change record and continue.
- **CONCERNS** (exit 1): each warning must be fixed, or recorded in the change record as accepted with a reason. A warning that is accepted without a reason is not accepted.
- **FAIL** (exit 3): fix every error before anything else. Errors include an unknown ID in `Covers:`, a story without `Verify:`, or a bad `Status:` value.

Run it again after each edit, and record the final verdict in section 6 of the change record.
