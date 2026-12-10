---
name: delivery-retrospective
description: "Runs an evidence-sourced retrospective of a finished epic, milestone, sprint or project. Compares the plan with what actually shipped using the plan or ticket files, commits and diffs, pull requests and reviews, CI runs, reverts and follow-up fixes. Follows up the previous retro's actions first, checks that each finished story's acceptance check was actually run, cites a commit, PR, ticket or CI run for every finding, keeps it blameless, limits action items to a few with one owner, a due date and a check each, and recommends accept, accept with follow-ups or reopen for the user to decide. Its script measures plan against actual from git and validates action items. Use when the user asks for a retro, retrospective, sprint or milestone review, lessons learned, what went well, or whether finished work can be closed. For a live outage or its postmortem use incident-response instead; to stop mid-build because the plan is wrong use course-correction; to plan the next piece of work use project-planner."
---

# Delivery retrospective

Memory of a sprint favours the last week and the loudest moment. The repository does not: it records which stories landed, which were added late, what was reverted, how many review rounds a change took and how often CI went red. This skill builds the retrospective from that record first, then adds people's impressions as leads to check. The result is a document with sourced findings, a short list of action items someone will actually finish, and an acceptance recommendation the user decides on.

`scripts/retro_evidence.py` does the counting. `measure` reads git (read-only) or an exported log and reports plan against actual; `check-actions` rejects action items that have no owner, no date or no check.

## When to use

- An epic, milestone, sprint, release or project has finished and someone asks for a retro, a review, lessons learned or "what went well and what didn't".
- Someone asks whether finished work can be closed or accepted, or whether it met what it promised.
- The previous retrospective's action items need following up.
- Several stories were built in separate sessions or by separate agents, and nobody has looked at the whole change together.

## When not to use

- Production is down, or the user wants the postmortem of an outage: use [incident-response](../incident-response/SKILL.md). An incident is one event on a clock; this skill reviews a body of planned work.
- The build is still running and the plan has turned out wrong: use [course-correction](../course-correction/SKILL.md). Its short keep going, replan or stop verdict is about a change in flight, not a review of finished work.
- Planning the next epic or sprint: use [project-planner](../project-planner/SKILL.md). Hand it the lessons this skill produces.
- Reviewing one pull request: use [pr-review-and-description](../pr-review-and-description/SKILL.md). Writing release notes: use [release-and-changelog](../release-and-changelog/SKILL.md).

## Authority

- Reading git history, plan and ticket files, pull requests and CI results needs no extra permission. Keep git read-only: `log`, `show`, `diff`, `merge-base`. Never check out, reset or rebase to "see" old state; use `git show <sha>:<path>` instead.
- The only file you write without asking is the retrospective document. Do not change story statuses, close or reopen tickets, file new tickets, revert code or edit plan files. Propose those as action items. The retrospective judges the record; if it edits the record, the record stops being evidence.
- Acceptance is the user's decision. Recommend with evidence, then ask with your agent's structured question tool (for example `AskUserQuestion` in Claude Code or `AskQuestion` in Cursor); if none exists, ask one consolidated question in chat and wait.

## Workflow

1. **Fix the scope.** Name the work, the plan file (stories with ids), the revision range or dates, and the criteria the work promised to meet. Take the range from tags, milestone dates or `git merge-base`; write it down, because every number depends on it. List any story that is not finished now: it rules out a plain accept. Create the retrospective document as a skeleton ([references/retro-document.md](references/retro-document.md)) and fill it as you go, so an interrupted run resumes from the file.
2. **Follow up the previous retrospective first.** For each of its action items record one of: landed (cite the commit, file or run), not landed, no evidence found, or dropped (with the reason). "No evidence found" is not "not done": say which one you checked. An action that missed twice is a finding about how actions are chosen. A team that never checks its last actions writes the same ones every time.
3. **Gather evidence before opinion.** Run `measure` (below), and export pull requests and CI runs if the forge allows ([references/evidence-and-metrics.md](references/evidence-and-metrics.md)). Ask the user for going-in concerns ("a story that felt rushed?"), but treat each answer as a place to look, not a finding. Record every source you could not read, so a reader can tell "checked and clean" from "never checked".
4. **Measure plan against actual.** Stories planned, added mid-way, dropped and split; estimate against actual span; reopened stories; reverts and fix commits after a story first merged; review rounds; CI failure rate. Read each number as a question, not a verdict: a file changed by four stories is a place to open the diff, not proof of a god class.
5. **Check that each acceptance check was run.** For every finished story, find its acceptance check (the `Verify:` line or acceptance criteria) and evidence that it ran: a CI job that runs that test, output pasted in the pull request, or a dated manual check. A green build proves only the tests that exist; it proves a story's check only if one of those tests is that check. Where the check is local, read-only and cheap, run it now and record the output. A finished status with no run evidence makes the story unverified.
6. **Write findings in three layers.** *What happened*: the fact, with its citation. *Why*: the contributing cause, marked "inferred" where you are reasoning rather than quoting. *What we will change*: the action, or "nothing" with a reason. Drop any finding you cannot cite. Keeping the layers apart stops a guess about cause from being read as a fact.
7. **Find the repeated pattern.** Look for a cause that shows up in two or more stories, at the seams between stories that no single review saw, or in the same file across the range. Merge one-off annoyances into a single line or leave them out. Ten small complaints get no action; one pattern with evidence does.
8. **Keep it blameless.** Describe what the system allowed: which check, template, review step or instruction would have caught the problem. The script never reads author names, and the document does not rank people or attribute defects to them. If someone frames a finding as a person's fault, restate it as the missing safeguard and say why: blame teaches people to hide evidence, which ruins the next retrospective.
9. **Choose a few action items.** At most three open items by default, counting any carried over. Each has one owner (a person or a named role, never "the team"), a due date, and a check someone else can run to see it is done. Prefer changes to checks, CI, templates and project instructions over intentions such as "be more careful". Validate with `check-actions` until it exits 0 ([references/action-items.md](references/action-items.md)).
10. **Recommend acceptance and ask.** Use the rules below, give the evidence for the recommendation, and ask the user. Record their decision and the date in the document. With no decision, record "not accepted: decision pending", never a silent accept.
11. **Feed lasting lessons back.** A lesson seen in two stories, or in two retrospectives, becomes a proposed line in the project's instruction file (`AGENTS.md` or its equivalent) or in a skill, shown as a diff. Write it only after the user says yes. A lesson that lives only in a retro document is forgotten by the next session.

## Acceptance recommendation

| Recommend | When |
| --- | --- |
| accept | Every story is finished or dropped with a reason, every finished story's acceptance check has run evidence and passed, and no blocking finding is open. |
| accept with follow-ups | The promised criteria are met; the remaining findings are not blocking, and each one is an action item with an owner, a due date and a check. |
| reopen | A story is unfinished, an acceptance check failed or never ran, a revert left a promised criterion unmet, or a blocking finding is open. Name the stories or criteria that would have to change. |

A status of "done" in the tracker is a claim, not evidence. If the only proof a story works is that someone moved its card, it is unverified, and the recommendation cannot be accept.

## Measure plan against actual

```bash
python3 <skill-folder>/scripts/retro_evidence.py measure --repo <repo> --range <base>..<head> --plan <plan.md> [--forge <forge.json>] [--json]
python3 <skill-folder>/scripts/retro_evidence.py measure --log <exported.log> --plan <plan.md>
python3 <skill-folder>/scripts/retro_evidence.py check-actions <actions.md> --previous <last-actions.md> --max-open 3
```

`<skill-folder>` is the folder this SKILL.md is in. `measure` matches whole story ids in commit messages (`S-ui-1` does not match `S-ui-10`), attributes a branch's unnamed commits to the story its merge names, and counts a revert or fix as rework only when it lands after the story's first merge. It also lists ids that commits mention but the plan never listed, which is how late additions show up. It exits 0 with a report; add `--strict` to exit 1 on evidence gaps. `check-actions` exits 1 with findings, 0 when every open item passes. Both exit 2 on unreadable input. Formats are in [references/input-formats.md](references/input-formats.md).

The numbers are leads. A squash merge without the id hides a story's commits; a rebase can make a fix look like original work. Confirm any number you put in a finding by opening the commit or pull request it came from.

## Common mistakes

- Writing the retrospective from the conversation or the tracker's statuses instead of the repository.
- Treating commit counts or lines changed as productivity, or comparing people by them.
- Recording "not done" for a previous action when nothing was checked; that is "no evidence found".
- Listing every complaint as an action item, so none gets done.
- Accepting because every card says done, without finding the run of each acceptance check.

## References

- [references/evidence-and-metrics.md](references/evidence-and-metrics.md): read when collecting evidence from git, pull requests and CI, choosing a range, or reading what a metric can and cannot show.
- [references/action-items.md](references/action-items.md): read when writing action items, following up a previous retrospective, or turning a lesson into a project rule.
- [references/retro-document.md](references/retro-document.md): read when starting the retrospective document; it has the section outline and a worked example.
- [references/input-formats.md](references/input-formats.md): read when writing the plan, log, forge or actions file for the script.
- [references/sources.md](references/sources.md): read to see which documentation backs a rule.

## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
