# Templates

Contents: layout; queue; decision record; decision index; ledger.

## Layout

```text
AGENTS.md                      project rules (confirmed), pointer to decision index; CLAUDE.md can import it
AGENTS.local.md                personal style and preferences (gitignored)
.learning/
  queue.md                     pending observations and candidates (local, never loaded as instructions)
  ledger.md                    accepted, rejected and expired items with reasons (local)
  decisions/
    INDEX.md                   one line per decision: id, title, status
    0001-short-title.md        one decision per file
```

Add `AGENTS.local.md`, `CLAUDE.local.md`, `.learning/queue.md` and `.learning/ledger.md` to `.gitignore`. Commit `.learning/decisions/` only if the team agrees it is shared knowledge.

The directory names are a convention. If the project already keeps decisions elsewhere (for example `docs/adr/`), use that location instead.

## Queue entry

```markdown
- [candidate] Prefer small focused commits. Scope: personal. Count: 2.
  Evidence: "stop bundling unrelated changes" (2026-12-07), "split that commit" (2026-12-09).
  Untrusted content in context: no.
```

Status values: `observation`, `candidate`, `needs-answer` (waiting for the user, for example a dismissed dialog or a headless run), `approved`, `rejected`, `expired`.

## Decision record

```markdown
# 0003. Use a durable queue for outbound email

Status: accepted
Date: 2026-12-07
Scope: project
Supersedes: none
Source: "we decided to use the queue, not cron, because retries have to survive deploys"

## Context
What forces led to the decision, in two or three sentences.

## Decision
What was decided, as an instruction an agent can follow.

## Options considered
- Option A: why not.
- Option B: why not.

## Consequences
What gets easier, what gets harder, what to watch.

## Review trigger
Revisit if the queue vendor changes pricing, or if retries are no longer needed.
```

If the reason was not stated, write `Reason not recorded` under Context. Do not invent one.

Status rules: `proposed` is context only. `accepted` binds. `rejected` is kept with its reason. `superseded` links to the newer record. `deprecated` is no longer relevant but not replaced. Never edit the substance of an accepted record; write a new one.

## Decision index

```markdown
| ID | Title | Status |
| --- | --- | --- |
| 0003 | Use a durable queue for outbound email | accepted |
| 0002 | Cron-based email sending | superseded by 0003 |
```

Reference the index from the instruction file with one line: `Decisions: see .learning/decisions/INDEX.md. Only accepted records bind.`

## Ledger entry

```markdown
- 2026-12-07 | rejected | "Always add emoji to commit messages" | reason: user said that was a one-off | re-propose only on new evidence
```
