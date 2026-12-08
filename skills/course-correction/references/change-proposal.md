# Change proposal

Read this when you write a proposal. It holds the template, the trigger types, the options table, the size routing and the re-approval list. The proposal is one file under the planning folder's `changes/` directory, named `CR-<yyyy-mm-dd>-<n>-<short-slug>.md`.

## Contents

- [Trigger types](#trigger-types)
- [The record template](#the-record-template)
- [Options table](#options-table)
- [Size routing](#size-routing)
- [Re-approval list](#re-approval-list)
- [Common mistakes](#common-mistakes)

## Trigger types

Pick the one that fits best. If two fit, name the one that started the chain and mention the other in the issue section.

| Type | What it looks like | Evidence to quote |
| --- | --- | --- |
| New requirement | A user or stakeholder asks for behaviour that no `CAP-nn` covers | The dated message, or the ticket and its text |
| Changed requirement | A `CAP-nn` no longer matches what is wanted | The dated message, and the line in `requirements.md` |
| Failed assumption | A statement in `decisions.md` or `design.md` is false in practice | The command output or observed behaviour that contradicts it |
| Blocked dependency | Another team, service, licence or data source stops a story | The error, the ticket or the email, with its date |
| Scope creep | A story needs more than one session's budget, or an epic needs more than eight stories | The changed-line count, or the list of extra work |
| Unverifiable story | The `Verify:` line cannot be run, or does not prove the story | The step that fails, and why the check does not reach the behaviour |

Why the type matters: each type points at a different artefact to fix. A failed assumption means a decision changes. A blocked dependency may need only a question and a status change. Naming the type first stops the proposal from fixing the wrong file.

## The record template

Copy this into `changes/CR-<yyyy-mm-dd>-<n>-<short-slug>.md`. Fill every section. Write "none" when a section is empty. Do not delete a section.

```markdown
# Change record CR-2026-12-10-1: Newest-first scope view

Status: proposed
Trigger: changed requirement
Size: major
Date opened: 2026-12-10

## 1. Issue

What was found, in plain words, then the evidence:
- Message from the project lead, 2026-12-10: "newest changes first on the scope page".
- `requirements.md:6`: CAP-02 says oldest first.
- Story S-scope-3 is built with oldest-first ordering (commit abc1234).

## 2. Impact

Command: `python3 <skill-folder>/scripts/impact.py planning/approved-scope CAP-02`

- Requirements affected: CAP-02 (wording).
- Design decisions affected: none in `design.md`; `decisions.md` has no entry on ordering.
- Stories affected: S-scope-3 (status built, reopen if option B).
- Code already built: `scope/list_changes.py`, `tests/test_list_changes.py` (from git log).

## 3. Options

| Option | What changes | Cost | Risk | Stays unverified |
| --- | --- | --- | --- | --- |
| A. Keep oldest first; add newest-first view as CAP-03 | New requirement and one story | One story, no rework | Two orders to keep in step | Nothing new |
| B. Rewrite CAP-02 to newest first; reopen S-scope-3 | Wording of CAP-02, S-scope-3 to draft, one decision line | One story rebuilt and its code reverted | Built code is lost if the user changes their mind | Nothing new |
| Stop | Nothing | None | The first release has no sort order | Everything |

## 4. Recommendation and rollback

Recommend A: it keeps the built story valid and adds one story.

Rollback: the state before the change is commit abc1234. Under A, no built code changes; to undo the planning edits, restore `requirements.md`, `epics/approved-scope-register.md` and `decisions.md` from that commit.

## 5. Re-approval needed

- [ ] Option chosen: A or B (user to choose).
- [ ] New requirement CAP-03 wording.
- [ ] Accepting any checker CONCERNS listed in section 6.

## 6. Artefacts updated

- `requirements.md`: CAP-03 added after approval.
- `decisions.md`: `- 2026-12-10: Scope changes are shown oldest first and newest first in two views.`
- `epics/approved-scope-register.md`: story S-scope-4 added as draft.
- Plan check: PASS on 2026-12-10, or CONCERNS with each warning accepted here.
```

Fill the template with real content. The example above is illustrative only; do not copy its IDs or dates into a real record.

## Options table

Give at least two options. Put "stop" in the table when the goal may no longer hold. Each row needs all five columns:

- **What changes**: name the requirement IDs, decision lines, story IDs and files.
- **Cost**: the number of stories and built files affected. Use counts, not estimates of time, since the planning folder holds no time data.
- **Risk**: what could go wrong and for whom.
- **Stays unverified**: the behaviour no check would cover after the option is taken.

Why five columns: the user chooses between options on cost and on what is left unproven. An option that hides either is not yet a choice.

## Size routing

The size sets who must approve and how far back the work goes.

| Size | Typical trigger | Who approves | Work that goes back |
| --- | --- | --- | --- |
| Minor | A story's wording or `Verify:` line, no requirement or decision change | The implementer records it; the user is told | The story itself |
| Moderate | A decision changes, stories are split, merged or re-sequenced, or a built story is set back to `draft` | The user, before any edit | The affected stories and their code |
| Major | A requirement is added, retired or changes meaning, a design decision that several epics rely on changes, or the goal changes | The user, before any edit | Back through project-planner's Clarify and Plan stages for the affected epics |

Why routing by size: a minor change that waits for a full re-plan wastes the build, and a major change that is handled as a minor one hides a changed goal. The size makes the approval proportionate.

A proposal that cannot be routed cleanly is at least moderate. Route it up, not down.

## Re-approval list

Put each item the user must decide on a checkbox in section 5. Ask about these in the structured question dialog, and never pick for the user:

- the option chosen, or "stop";
- each requirement that is added, retired or reworded;
- whether built stories may be reopened to `draft`;
- whether each checker warning is accepted, and why.

Each dialog question has two to four options. Include the recommended option first and label it as recommended. Keep the header to twelve characters or fewer, for example `Option` or `Reopen`. Send further questions in a second dialog if there are more than four.

If no structured question tool exists, put the same questions in one chat message, numbered, and wait for the reply. An answer counts only when the user typed or chose it.

## Common mistakes

- **Writing the proposal before running the impact script.** The impact list then comes from memory and misses stories. Run the script first, then write section 2.
- **One proposal for three triggers.** Each trigger gets its own record, or the approvals blur together. Link them in section 1 if they share a cause.
- **Changing the Verify line to make the story pass.** That is a requirement change. Put it in section 5.
- **Leaving section 4 blank.** Without a rollback the user cannot approve the risk. Name the commit, even if it is the current HEAD.
- **Treating "stop" as a failure.** Stop is an option with a cost, too: the goal goes unmet. Show that cost in the table.
