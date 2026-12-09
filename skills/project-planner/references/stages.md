# Planning stages

Read this before starting a plan, or when you are unsure how much planning the work needs.

## 1. Clarify

Answer: why build it, for whom, and is it worth building?

Output: `brief.md` with these sections.

- **Restated goal**: three to five sentences in your own words: the outcome and the reason behind it, what appears out of scope, which parts the user stated and which you inferred, and the single question whose answer would change the plan most. Write it before anything else in the brief and show it to the user, so a misreading surfaces before any requirement depends on it.
- **Problem**: what goes wrong today, in the users' words where possible.
- **Users**: who is affected and how often.
- **Goals**: what success looks like, with a measure where the inputs give one.
- **Non-goals**: what is explicitly out of scope.
- **Sources**: every document, note or conversation used, with its date.
- **Size and risk**: the size chosen from the table below, and why.
- **Open questions**: link to `questions.md`.
- **Problem in standard terms** (optional): the field's names for the problem, each with a checked citation. See [naming-the-problem.md](naming-the-problem.md).

Stop and ask when the problem itself is unclear. Do not write requirements for a problem nobody has named.

## 2. Plan

Answer: what exactly must the system do, what must agree across the work, and in what order is it built?

Output, in this order:

1. `requirements.md`: numbered capabilities. Each capability says what the system shall do and, where it matters, a limit or a measure. Keep it free of implementation detail.
2. `design.md`: only the decisions several epics depend on. Typical entries are the shared data model, the interfaces between parts, platform and security constraints, and the UX rules that apply everywhere. Each entry names the decision and the requirement it serves.
3. `epics/<slug>.md`: one per epic. Full stories are written for the next epic to build. Later epics can hold an outline with the `Covers:` line and a one-line goal, and get their stories when their turn comes.
4. `decisions.md`: each confirmed answer, dated.

Requirements that still need discovery get their own short planning pass before epics are cut. Do not cut epics from requirements nobody has agreed.

## 3. Check

Run the checker on the folder. Read the verdict and each finding. Fix errors first, then decide each warning: fix it, or record in the hand-off why it stays. Re-run after each change.

## 4. Hand off

Hand-off means the next person or session can start a story without the planner in the room. Before handing off:

- every story in the epic being built is `ready`;
- every blocking question is answered or the stories that depend on it are `draft`;
- `design.md` has no decision that is only in someone's head.

A build session takes one ready story, builds it, runs its `Verify:` steps where possible, and sets it to `built`. It does not set `done`. Setting `done` is a person's decision, made after they have run the check.

## Sizing table

| Shape of the work | Planning unit | Example |
| --- | --- | --- |
| One behaviour or a fix | Standalone story | Correct the total when a discount is removed |
| Several stories for one capability a user sees working | Epic | Save and list approved items |
| Several related capabilities that ship together | Initiative (folder of epics) | A review workflow: request, approve, reject, history |
| Coordinated initiatives across teams | Programme (folder of initiatives) | Several products moving to one sign-in |

Scope and coupling set the number of stories. Risk, unclear requirements, shared technical contracts and several stakeholders raise how much is written and signed off before building starts. A small, well-understood change needs a short brief and one epic. A high-risk change with shared contracts needs decisions recorded before any story is written.

## Story lifecycle

| Status | Meaning | Who sets it |
| --- | --- | --- |
| `draft` | Details still open; not to be built | The planner |
| `ready` | Complete enough to build without questions | The planner, after checking |
| `built` | Code written, tests run, verify steps attempted | The builder |
| `done` | Verified by a person | A person only |

A story returns to `draft` when a question it depends on is reopened.

## Epic review

When an epic is finished, review it once against its `Covers:` requirements. For each requirement, name the story or stories that deliver it and the check that proves it. A requirement with no delivering story is either a gap to fill or a requirement to retire with a dated decision. Record the review's verdict at the top of the epic file as `Review: pass` or `Review: replan`, with a dated reason.
