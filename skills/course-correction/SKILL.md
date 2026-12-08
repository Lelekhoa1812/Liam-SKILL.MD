---
name: course-correction
description: "Stops a build when the plan turns out wrong and turns the problem into a change proposal before anything else changes. Use it when a requirement changes or is added mid-build, an assumption in decisions.md or design.md proves false, a dependency is blocked, scope creeps past its epic, or a story's Verify line cannot prove the story. Also use when the user says change the plan, replan, what does this affect, write a change proposal, run a retro, or should we keep going. It finds every affected requirement, epic and story with a script instead of memory, sets out options with cost and risk, names the rollback, lists what the user must re-approve, updates the planning files, and records a retrospective verdict of keep going, replan or stop. Works on a project-planner folder. Do not use for a bug in code the plan already covers, review findings on a diff, or first-time planning."
---

# Course correction

When the build meets reality the plan did not allow for, building on quietly makes the wrong thing faster and the rework bigger. This skill stops the build, records the evidence, measures what the change touches, offers options with their costs, and waits for the user to approve before any planning file or story changes. It ends with a short retrospective that says whether to keep going, replan or stop.

The planning folder is the one [project-planner](../project-planner/SKILL.md) produces: `requirements.md`, `design.md`, `decisions.md`, `questions.md` and `epics/`. Read [references/planning-record.md](references/planning-record.md) before writing any file in that folder.

## When to use

- A requirement changed, or a new one arrived, while stories were being built.
- An assumption written in `decisions.md` or `design.md` proved false: the API does not behave as the plan says, a data limit is different, a user type was missed.
- A dependency is blocked (another team, a service, a licence) and a story cannot finish as written.
- Scope has crept: the work needs more stories than the epic holds, or a story has grown past the session budget that project-planner sets.
- A story's `Verify:` line cannot be run, or passes or fails for a reason unrelated to the story.
- The user says "replan", "change the plan", "what does this affect", "write a change proposal", "run a retro", or "should we keep going".

Do not use it for:

- A bug in code the plan already covers. That is a single fix: use [bugfix-with-failing-test](../bugfix-with-failing-test/SKILL.md).
- Findings from reviewing a diff. Use [code-review-fix-discipline](../code-review-fix-discipline/SKILL.md).
- Writing the first plan, or checking an unstarted plan. Use [project-planner](../project-planner/SKILL.md).
- Choosing which skill to run. Use [find-skill](../find-skill/SKILL.md).
- A change inside one story that leaves its requirements, `Verify:` line and decisions as they were. Make the change, note it in the story's commit, and carry on. A proposal for that is process for its own sake.

## Workflow

1. **Stop building.** Write no more code and edit no plan file until the change is approved, or step 6 routes it as minor. Record the current state: `git status`, the story in progress, and the files already changed. Do not revert anything yet. Building further on a premise that may be false adds rework you then have to undo, and reverting now destroys the evidence.
2. **Record the trigger with evidence.** Name the trigger type (new requirement, failed assumption, blocked dependency, scope creep, unverifiable story) and quote the evidence: the failing output, the file and line, the commit, or the user's dated message. Evidence is what the trigger rests on, not a recollection. If you have no evidence, write "assumed" beside the claim and ask the user before acting on it.
3. **Measure the impact with the script.** For each changed ID run:

   ```bash
   python3 <skill-folder>/scripts/impact.py <planning-folder> <CAP-nn | S-<epic>-<n>>
   ```

   Then read each listed story and its `Verify:` line, and check `decisions.md` and `design.md` for entries that depend on the changed thing. The script matches whole IDs only, so `CAP-01` does not match `CAP-010`. Do not state an impact the script has not listed. Add the code already built: list the files each built story touched, from `git log` or `git diff`.
4. **Write the options.** Give at least two, one of which is the smallest change that keeps the goal. Include "stop" when the goal itself no longer holds. For each option state what changes in requirements, design, stories and code; the cost in stories and files; the risk; and what would stay unverified. Use the table in [references/change-proposal.md](references/change-proposal.md).
5. **Recommend and define the rollback.** Recommend one option and say why. The rollback names the commit that is the state before the change, the planning files to restore, and the story statuses to set back. Rolling back code needs the user's approval.
6. **Route by size.** Decide the size from the trigger and the impact list:
   - **Minor**: wording in one story or its `Verify:` line; no requirement and no decision changes. The implementer can amend it, record it in the change record and re-run the check. Tell the user.
   - **Moderate**: a decision in `decisions.md` changes, stories are split, merged or re-sequenced, or a built story goes back to `draft`. Get approval before editing.
   - **Major**: a requirement is added, retired, or its meaning changes; a design decision that several epics rely on changes; or the goal changes. Get approval, and send the affected work back through project-planner's stages.
7. **Ask for approval** for a moderate or major change; a minor change needs only a note to the user. Use your agent's structured question tool (for example `AskUserQuestion` in Claude Code or `AskQuestion` in Cursor). Put at most four questions in one dialog, each with two to four options and a header of twelve characters or fewer. Use one consolidated chat question if no such tool exists. Ask for the chosen option, each requirement change, whether built stories may be reopened, and each `CONCERNS` warning you propose to accept. Never pick an option for the user; an answer counts only when they chose it.
8. **Apply only what was approved.** Edit the planning files, set story statuses, add the dated decision line, and write the change record under `changes/`. Then run project-planner's checker on the folder: `python3 <project-planner-skill-folder>/scripts/plan_check.py <planning-folder>`. The verdict must be PASS, or CONCERNS with each warning recorded as accepted in the change record. Leave code alone unless the approved option covers it.
9. **Write the retrospective and a verdict.** Use [references/retrospective.md](references/retrospective.md). The verdict is keep going, replan or stop. Keep going resumes the next `ready` story. Replan returns to project-planner's Plan stage. Stop leaves the repository in a clean, described state and reports to the user.

### Worked example

Story `S-scope-3` (list changes oldest first) is built. A stakeholder's message dated 2026-12-10 asks for newest first. The trigger is a changed requirement, with that message as its evidence.

- `impact.py <planning-folder> CAP-02` lists the epic `approved-scope-register.md`, its three stories, and `S-scope-3` as `built`, so it is flagged for reopening.
- Option A: keep oldest first and add a newest-first view as a new requirement `CAP-03`. Cost: one epic story. Risk: two orders to maintain.
- Option B: rewrite `CAP-02` to newest first (same ID), reopen `S-scope-3` to `draft`, add a dated decision. Cost: one story rebuilt. Risk: the built code must be reverted.
- Recommend A because it keeps the built story valid. Size is major, because a requirement is added. Ask the user to choose A or B. The rollback is the commit before the change; under A, `S-scope-3` stays `built` and nothing is reverted.

The proposal stops there until the user chooses.

## Rules

- **Stop before building more.** Building on a premise that may be false produces rework that must be undone, and the user has not yet agreed what the change is.
- **Evidence or it is not a trigger.** A trigger with no quoted evidence leads to a wrong change. The user can confirm an assumption in one reply; that is cheaper than undoing the wrong change.
- **Take the impact from the script.** IDs buried in prose are easy to miss, and a memory of "which stories used CAP-02" is wrong often enough to matter. The script lists exact matches with file and line.
- **Never renumber an ID.** `CAP-nn` and `S-<epic>-<n>` are the handles that the script, the decisions log and the change records use. A retired requirement is marked in its heading, not renumbered or deleted.
- **Reopen built stories only through the change record.** The code exists and its `Verify:` may now be wrong. Setting a story back to `draft` silently loses that trail.
- **Do not weaken a `Verify:` line to make it pass.** An easier check is a scope change in disguise. Changing a check is a requirement change and needs approval like any other.
- **Dated decisions only.** Each approved decision goes in `decisions.md` as `- YYYY-MM-DD: text`. The checker warns on any other bullet, so an undated line costs a warning on every later check.
- **Change records go in `changes/`, not `epics/`.** The checker reads every file in `epics/` as an epic and fails one that has no `# Epic:` heading. Keeping records apart keeps the check clean.
- **Do not revert code without approval.** Partial work may be what the user wants to keep, and reverting it is hard to undo.
- **Escalate after five change records on one story.** Repeated replanning of the same story means the plan is not converging. Stop and ask the user for a decision rather than proposing a sixth change.
- **Record each unmet check as "not accepted".** A `Verify:` that fails and has no human decision stays not accepted. Silently accepting it turns a known gap into an unknown one.

## References

- [references/change-proposal.md](references/change-proposal.md): the change record template, the trigger types, the options table, routing and the re-approval list. Read this when you write a proposal.
- [references/planning-record.md](references/planning-record.md): how to record a decision, a question, a status change and a retired requirement so project-planner's checker still passes, and how to run `impact.py`. Read this before you edit any file in the planning folder.
- [references/retrospective.md](references/retrospective.md): the retrospective record, the evidence rule for each finding, and the keep going, replan and stop verdicts. Read this at the end of every proposal and whenever the user asks for a retro.
- [references/sources.md](references/sources.md): where each rule came from and which parts are this skill's own. Read this when you are asked why a rule exists.

## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
