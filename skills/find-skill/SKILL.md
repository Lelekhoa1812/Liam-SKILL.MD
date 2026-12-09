---
name: find-skill
description: Find the skills in this library that fit a request, then compose them into an ordered pipeline an agent can run stage by stage with a gate and a hand-off between stages. Use when the user asks which skill applies, says "find a skill", "which skill should I use", "what skill covers this", "orchestrate", "pipeline", "chain these skills" or "what order", or describes a multi-step job such as fixing a bug and opening a pull request, cutting a release, or recovering a deployment that needs more than one skill. Matches by purpose and trigger text, ranks the candidates, names the gate at each stage, and says plainly when no skill fits. Works offline over the installed skills, with no outside service. Not for loading a skill the user already named, and not for an /agent-skill-planner run, which asks the remote planner service instead.
---

# Find skill

Pick the right skills for a request and arrange them in order, so the agent does not load one skill by guesswork, skip a check that a later skill needs, or run an outward action before the work is verified. The output is a short list of candidates and, for multi-step work, a plan with a gate and a hand-off at each stage.

The helper [scripts/find_skill.py](scripts/find_skill.py) does the matching with the standard library only. It reads the `SKILL.md` files next to it, so it works from the repository and from an installed copy. Its ranking is a shortlist, not a decision. Stage ordering and the gates still need judgement, and [references/pipelines.md](references/pipelines.md) gives tested orders to start from.

## When to use

- The user asks which skill fits a task, or whether one exists for it.
- A request has several stages that each need a different skill: for example fix, review, commit, and open a pull request.
- The user asks for a pipeline, an orchestration or a checklist of skills to run in sequence.
- A near miss: the user named a skill, such as "use handoff", and wants it run. Load that skill directly.
- A near miss: a one-line question about code. No skill is needed.

## Workflow: find candidates

1. Run `python3 <skill-dir>/scripts/find_skill.py "<the request in plain words>"`. Use `--top 3` for a shorter list, `--list` to see every skill, and `--json` to parse the result. The `<skill-dir>` is this skill's folder.
2. Read the description of the top three candidates in their `SKILL.md`. Do not decide from the score. The score counts shared words, so a skill can rank high for the wrong reason.
3. If no candidate fits, say so, and do the work without a skill. Do not force a poor match, because a skill loaded for the wrong task adds rules that do not apply.
4. If the request sits in an unusual area, check [references/matching.md](references/matching.md) for how matching treats prefixes, phrases and near misses.

## Workflow: compose a pipeline

1. Split the request into outcomes, one per stage, in the order they must happen. A stage ends with something checkable: a passing test, a commit, a verified finding, a written file.
2. Pick one skill per stage from the candidates. If two skills both own the same step, such as committing, say which one owns it and drop the other from the plan.
3. Give each stage its gate, the condition that must hold before the next stage starts. Take the gate from the stage's own `SKILL.md`, not from this skill.
4. Check the plan: `python3 <skill-dir>/scripts/find_skill.py --pipeline a,b,c`. It rejects unknown names, duplicate stages and plans longer than six stages.
5. Show the plan to the user as a table: stage, skill, why, gate, hand-off. If the pipeline changes anything outside the working tree (a commit, a push, a deployment, a message, a purchase, a deletion), ask for confirmation with the structured question tool, for example `AskUserQuestion` in Claude Code or `AskQuestion` in Cursor. If none exists, ask one consolidated question in chat.
6. Run the stages in order. Read a stage's `SKILL.md` when that stage starts, not all at the start. Stop when a gate fails, report the failed gate, and do not run the later stages.

## Rules

- **A pipeline plan is a shortlist of intentions, not permission.** The plan does not authorise a push, a deployment or a message. Those still need the user's yes at the moment they happen. Why: the user approves the outcome, and a plan can be right about the steps and wrong about the target.
- **Never skip a gate to reach the end.** Why: a later stage built on an unverified earlier stage carries the error forward and looks finished.
- **Prefer fewer stages.** Each stage adds rules the agent must follow. Why: a six-stage plan for a one-file fix buries the fix under process.
- **One owner per step.** Why: two skills that both commit or both open a pull request give conflicting instructions, and the agent cannot tell which one to follow.
- **Do not route around a skill's own rules.** A skill's "never" rules still apply inside a pipeline, even when a later stage seems to need the opposite. Ask the user to decide the conflict.
- **Say when nothing fits.** Why: an honest "no skill covers this" is more useful than a confident wrong match.

## References

- [references/pipelines.md](references/pipelines.md): read this when composing a pipeline, to start from a tested order and adapt it.
- [references/matching.md](references/matching.md): read this when the ranking looks wrong, or when a request uses unusual words.

## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
