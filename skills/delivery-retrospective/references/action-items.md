# Action items and follow-through

Read this when writing action items, following up the previous retrospective, or turning a lesson into a project rule.

## A good action item

Each open item answers four questions, and `retro_evidence.py check-actions` rejects the ones that do not:

- **What changes?** A check, a CI job, a template, a script, an instruction file, a step in a process. Not an intention: "be more careful with migrations" changes nothing that the next person meets.
- **Who owns it?** One person or one named role. Shared ownership means each person assumes someone else has it.
- **By when?** A date. "Next sprint" moves with the sprint.
- **How will we know?** A check another person can run or observe: a command and its expected result, a required CI job, a file that exists with a field filled, a count over the next few pull requests.

Weak: "Improve testing of check-in. Owner: team. Due: soon. Check: fewer bugs."

Strong: "Add an end-to-end test for the no-show release path to the required CI checks. Owner: tech lead. Due: 2027-01-15. Check: `e2e-noshow` is listed in required checks and fails when the release timer is disabled."

## How many

Default to three open items at most, carried-over items included (`--max-open` changes the limit). Teams finish few actions; a long list spreads attention until nothing lands, and the next retrospective inherits the backlog. To cut the list:

1. Merge items that address the same pattern.
2. Keep the items that change a system (a check, a gate, a template) over items that ask people to remember.
3. Move the rest to the document's "considered, not chosen" list with a one-line reason. They stay visible without becoming promises.

## Following up the previous retrospective

Do this before gathering new findings. For each previous item, record:

| Outcome | Record |
| --- | --- |
| landed | The evidence: commit, file and line, CI job, link. |
| not landed | What happened instead, if known. Carry it over (raise `Carried over:`) or drop it with a reason. |
| no evidence found | What you looked for and where. This is not "not done"; say so. |
| dropped | The reason, and who agreed. |

An item carried over twice needs a decision, not a third carry: give it time in the plan, cut it to something smaller, or drop it with a reason. Run `check-actions <this-file> --previous <last-file>` to catch an open item that was silently left out.

## Turning a lesson into a project rule

A lesson that recurs (in two stories, two reviews or two retrospectives) belongs where the next session will read it, not only in this document:

- The project's instruction file (`AGENTS.md`, or whatever file the team's agents and contributors read first): repository conventions, build and test commands, mistakes that keep recurring.
- A skill, when the lesson is a procedure with steps and checks.
- A check or CI gate, when the lesson can be enforced. An enforced rule beats a written one.

Write the proposed change as a short diff in the document, with the evidence that it recurred. Apply it only after the user says yes, and keep each rule to one or two lines with its reason, so the file stays readable.

## Handing actions to planning

Action items that are product work (a missing feature, a bug) belong in the backlog, not in the retrospective. Write them as proposed tickets with the evidence attached, and let the user file them or take them into the next plan with [project-planner](../../project-planner/SKILL.md).
