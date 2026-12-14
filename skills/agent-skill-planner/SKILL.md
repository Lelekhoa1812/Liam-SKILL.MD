---
name: agent-skill-planner
description: Plans how an AI agent should use a library of skills by sending the task to the Agent Skill Planner (an A2A service), then saving a checked plan that says which skills to load, the exact step to load each one, how they combine, and the gate that proves each step is done. Use when the user runs /agent-skill-planner, names the planner service, or asks for a skill loadout or a plan that says when to load each skill and wants the remote planner to produce it. Needs network access to that service. Can first rank the local library with the Jev model (TypeSafe) when JEV_TYPESAFE_API_KEY is set. For a quick offline answer about which local skill fits, use find-skill instead.
---

# Agent Skill Planner

The Agent Skill Planner is a remote agent that reads a whole skill library and returns a step-by-step plan for a task. A team of model agents scouts the skills, drafts the plan, and has a skeptic review it against the real skill texts; every skill it names is checked against the catalogue. This skill sends the task, waits for the result, and saves the plan so the agent can follow it. The planner does the reasoning. Do not write the plan yourself in place of calling it.

Before the planner runs, the runner can also ask Jev, TypeSafe's System One model, to rank the local skill library for the task. Jev's candidates are passed to the planner as advisory context and recorded in `skill-suggestion.json`, and the saved plan is checked against them afterwards. Jev is optional: without a key the planner runs as before.

## When to use

- `/agent-skill-planner <task>`, or any request to plan which skills to use for a task.
- The user asks for a loadout, a sequence for combining skills, or a verification gate for each step.
- Not for a near miss: a task that one obvious skill covers, or a plain question. Answer those directly.

## Setup

The runner reads two environment variables. Set them where the agent runs:

- `PLANNER_URL`: the planner's base URL, `<planner-url>`, as your team gives it to you. It must start with `https://`. Plain `http://` is accepted only for `localhost`, `127.0.0.1` or `[::1]`, and the runner refuses any other URL before it sends the token.
- `PLANNER_TOKEN`: the caller's bearer token, sent only to `PLANNER_URL`. The runner does not follow redirects, so the token cannot be forwarded to another address.

If either is missing, stop and tell the user which one to set. Do not guess a URL and do not invent a token.

Optional, for the Jev skill suggestion:

- `JEV_TYPESAFE_API_KEY`: the TypeSafe API key. Without it the suggestion is skipped and the plan still runs. Keep it in the environment; never write it into a file or the task.
- `JEV_MODEL` (default `jev-latest`) and `JEV_BASE_URL` (default `https://api.typesafe.ai`, https only, or http for localhost). Set `--skills-root <dir>` to rank a different skill library; the default is the folder that holds this skill's own library. Pass `--no-jev` to skip the suggestion for one run.

## Workflow

1. Write the task to a file. Keep the user's words: the goal, constraints, repository, files involved and what done looks like. Do not summarise constraints away. If a missing detail would change the plan, ask one question with your structured question tool (for example `AskUserQuestion` in Claude Code, or one consolidated question in chat if none exists) before sending. Before sending, check the task for client-confidential, personal or classified material; if there is any, ask the user first and send only what they approve (see the data note in Rules).
2. Run the planner from the folder that holds this file:
   `node "<skill-dir>/scripts/plan.mjs" --task-file <task file> --out <plan folder>`
   `<skill-dir>` is the folder that contains this SKILL.md. Add `--max-rounds 1` to `3` only when the user asks; the default is 2 review rounds.
3. The command waits and prints progress to stderr. Let it finish. Do not poll it in a loop; it already waits.
4. If it exits with code 5 (still running after the time limit), run the same command again with `--resume <task id>` and the same `--out` folder. The task id is on stderr.
5. Read `<plan folder>/agent-skill-plan.md`. Load each skill at the step the plan gives, run the step, and check its gate before going on.
6. If the plan's confidence is `low` or `medium`, or it lists open questions, tell the user before acting on the uncertain parts.

The runner writes three files: `agent-skill-plan.md` (the plan a person reads), `agent-skill-plan.json` (the same plan as data) and `trace.json` (which role ran, how long each call took, and what the skeptic decided). It also writes `skill-suggestion.json`: the Jev status (`ok`, `skipped` or `unavailable`, with a reason), the verdict (`suggest`, `nothing_fits` or `no_skill_wanted`), the shortlist with its scores, the hint that was sent, and `planCheck`. `planCheck` lists which hinted skills the plan names, which it ignored, and which other library skills it names. It is a plain name match, so read the plan itself before trusting it. Only the plan folder is written.

Jev is a suggestion, not a decision. If `skill-suggestion.json` says `unavailable`, the plan is still valid; say so to the user rather than presenting the suggestion as checked.

## Exit codes

| Code | Meaning | What to do |
| --- | --- | --- |
| 0 | Plan written | Read the plan. |
| 1 | Usage or configuration | Fix the arguments or set `PLANNER_URL` and `PLANNER_TOKEN`. |
| 2 | Task too large (over 200,000 estimated tokens) | Shorten it, or split it into two planning requests. |
| 3 | Planner failed | Show the message to the user; do not retry blindly. |
| 4 | Token refused | Ask the user to check `PLANNER_TOKEN`. |
| 5 | Timed out | Run `--resume <task id>`. |
| 6 | Planner unreachable | Check `PLANNER_URL` and the network, then retry. |

## Rules

- The runner refuses tasks over 200,000 estimated tokens (characters divided by 3) before any network call. Split the work rather than cutting the constraints.
- A plan the skeptic did not approve is still returned, with lower confidence and the open issues listed. Never present such a plan as approved.
- The token is read from the environment and never printed or saved. Do not echo it, paste it into the task, or put it in a file in the repository.
- Only text is sent. Do not attach files or links to the planner; paste the relevant text into the task.
- The task leaves this machine. The text goes to the hosted planner service, which runs model agents on it. When Jev is enabled, the same task text also goes to TypeSafe's API, together with the public `SKILL.md` text of each skill in the library. Treat both as data sent to third parties: do not include secrets, credentials, personal data or client-confidential material unless the user has approved sending it. Remove or summarise those parts first, or pass `--no-jev`.
- Jev's answers are not stable from one call to the next. A suggestion can change between runs, so do not treat one run as proof of the right skill.
- Planning changes no code and no skill. It only writes the plan folder.

## References

- [references/a2a-calls.md](references/a2a-calls.md): the raw A2A calls, for an agent that cannot run the script.

## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
