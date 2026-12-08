# Sources

Read this when you are asked why a rule exists, or before you change a rule. Each entry says what it supported. Anything not listed here is this skill's own design and has no outside source.

The upstream repositories are not linked here. This folder is kept brand-neutral, so the links live in the maintainers' research notes, not in the skill. The research pass on 2026-12-09 read the files named below; the file names are given so a maintainer can find them again.

## Upstream sources

| Source | What it supported in this skill | How it was adapted |
| --- | --- | --- |
| Open-source agile method skill library (MIT licence), course-correction skill, release line 6.12.4 | The idea of a change proposal with an issue, an impact analysis, an approach, the old-to-new edits and a handoff. The routing of a change to minor, moderate or major, and the requirement of explicit approval before edits. | Structure reworded for planning folders. Added the rollback section, the options table with cost, risk and "stays unverified" columns, and the re-approval list. The rollback and the table columns are this skill's own. |
| Same library, retrospective skill, main branch | The evidence rule: every finding cites its source or is dropped. The "not accepted" rule: an unmet check without a human decision is recorded as not accepted, never silently accepted. | The verdict set is this skill's own: keep going, replan, stop. The upstream verdicts (accepted, accepted with open items, rejected) describe an epic review and were not used. |
| Same library, code-review skill, release line 6.12.4 | The cap of five loop-backs, after which the case goes to a person. | Applied to repeated change records on one story, not to review-fix loops. |
| Same library, readiness-gate reference | Not used in this skill. Covered by project-planner's checker. | None. |

## Repository sources

| Source | What it supported |
| --- | --- |
| `skills/project-planner/references/templates.md` and `skills/project-planner/scripts/plan_check.py` | The exact formats the checker reads: the decision date pattern, the question forms, the `Covers:` line, the story heading and `Status:` and `Verify:` lines, and the rule that every file in `epics/` is an epic. Read 2026-12-09. |
| `skills/project-planner/SKILL.md` | The stage order, the story statuses and who may mark a story `done`, the session size budget. |
| `docs/authoring.md` | The skill layout, the description as trigger, the required attribution ending. |

## This skill's own rules

These have no outside source. Each is explained where it appears.

- Stop before building further, and do not revert before approval (SKILL.md workflow step 1 and the rules).
- Take the impact from the script, which matches whole IDs (SKILL.md step 3; `scripts/impact.py`).
- Never renumber an ID; mark a retired requirement in its heading (planning-record.md).
- Keep change records in `changes/`, outside `epics/`, so the checker does not read them as epics (planning-record.md).
- The worked example and the `impact.py` script.
