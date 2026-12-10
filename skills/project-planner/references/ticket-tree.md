# The ticket tree: initiatives, epics, stories and dependencies

Read this when the plan has more than one epic, when stories must be built in a certain order, when the work has to be mirrored into a tracker, or when a change lands and the plan must be replanned. `scripts/tree_check.py` checks everything below. `plan_check.py` still checks each file on its own, so run both.

## The levels

| Level | Answers | Lives in | Done when |
| --- | --- | --- | --- |
| Initiative | Which outcome do we want, and how will we measure it? | `initiatives.md` | its `Measure:` is met, not when its epics ship |
| Epic | Which capability can a user see working alone? | `epics/<slug>.md` | every story is `done` and the capability works end to end |
| Story | Which slice can one session build and a person verify? | a `## Story` section in its epic | a person ran its `Verify:` step |

Add initiatives only when the work has more than one outcome or more than one team. A single feature is one epic and needs no initiative file. A larger programme of several initiatives is a heading above them in `initiatives.md`; do not add a fourth file level, because every level is one more place for the plan to drift.

## Formats

`initiatives.md`:

```markdown
# Initiatives

## Initiative I-1: Fewer failed checkouts
Goal: customers finish paying on the first try.
Measure: checkout failure rate below 2% for four consecutive weeks.
```

An epic names its initiative under its title, and a story names the stories it needs first:

```markdown
# Epic: Saved payment methods
Covers: CAP-03, CAP-04
Initiative: I-1

## Story S-pay-2: Charge a saved card
Status: ready
Verify: pay with a saved card and see the order confirmed without entering card details.
Depends on: S-pay-1
```

`Depends on:` lists story ids separated by commas, or `none`. A dependency means "cannot be built or verified until that story is built", not "related to". Every extra edge slows the plan down, so add one only when the order is real.

## What the checker enforces, and why

- **Every dependency exists, and none forms a cycle.** A cycle means no story in it can ever start.
- **No story is ahead of what it depends on.** A `done` story that depends on a `ready` one was verified against something that does not exist yet, so its `done` is not true. That is an error.
- **A `ready` story should not wait on a `draft` one.** The draft may still change shape. Settle it first, or move the dependant back to `draft`. This is a concern, not an error.
- **Every epic rolls up to an initiative once initiatives exist, and every initiative has a `Measure:`.** An outcome with no measure cannot be finished, only abandoned.

## Build order and what can start

```bash
python3 <skill-folder>/scripts/tree_check.py <planning-folder> --order
```

This prints the order to build the stories in (dependencies first) and the `ready` stories whose dependencies are already `built` or `done`. A build session picks from "can start now", never from the full list.

## Replanning when a change lands

When a requirement changes, a story turns out wrong, or `course-correction` produces a change proposal, start from the full impact, not from memory:

```bash
python3 <skill-folder>/scripts/tree_check.py <planning-folder> --impact CAP-04
```

It lists the stories that cover the target, every story that depends on them (transitively), the epics touched, and which of those are already `built` or `done` and must be checked again. Then:

1. Edit the requirement, keeping its id, and record the change in `decisions.md` with its date.
2. Move each affected `built` or `done` story back to `ready`, or note why its verification still holds.
3. Re-run `plan_check.py` and `tree_check.py` until both pass.

## Mirroring into a tracker

When the team tracks work in an issue tracker, the planning folder stays the source of truth, and the tracker mirrors it. Map initiative, epic and story to the tracker's parent and child issue types, put the stable id (`I-1`, `S-pay-2`) in each issue title, and mirror `Depends on:` as the tracker's "blocked by" link. Never create, close or bulk-edit tracker issues without the user's yes. Ask with your agent's structured question tool (for example `AskUserQuestion` in Claude Code or `AskQuestion` in Cursor); if none exists, ask in chat. Creating issues notifies people and is tedious to undo.
