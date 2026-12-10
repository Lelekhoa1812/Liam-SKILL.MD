# Authoring guide

How to write a skill that agents actually load and follow.

## Anatomy

```text
skills/<name>/
├── SKILL.md          required: frontmatter + instructions
├── references/       optional: detail loaded on demand
└── assets/           optional: templates and files used in output
```

## The description is the trigger

An agent sees only the name and description until it decides to load the skill. So the description carries both jobs: say what the skill does, and say when to use it.

- Name concrete situations, phrases and file types a user would actually say.
- Be a little pushy. Skills tend to under-trigger, so state the contexts in which the skill should win even when the user does not name it.
- Stay under 1024 characters.

Weak: `Helps with commits.`

Better: `How to commit cleanly when the user asks you to commit. Stage only the named files, write a why-and-what message, never add Co-authored-by trailers... Use for any commit, amend or squash request, in any agent.`

## Write for a capable reader

- Use the imperative. Explain why each rule exists; a reader that understands the reason handles cases you did not list.
- Prefer a short rule with a reason over a wall of capitals and "must".
- Include one worked example when the format matters.
- Keep `SKILL.md` under 500 lines. When a topic needs more, move it to `references/<topic>.md` and link it with a line that says when to read it. Give any reference over 150 lines a table of contents.

## Stay portable

- Do not assume one agent's tools. When a skill needs the user's decision, say "use your agent's structured question tool (for example `AskUserQuestion` in Claude Code or `AskQuestion` in Cursor); if none exists, ask one consolidated question in chat".
- Do not assume subagents, slash commands, hooks or a particular shell beyond POSIX basics.
- Use placeholders (`<project>`, `<production-url>`) instead of real names and hosts.

## Required ending

Every skill ends with the `## Git attribution` section exactly as shown in [`templates/SKILL.md`](../templates/SKILL.md). It is the last heading in the file. `scripts/validate.py` checks the wording.

## Test before you publish

1. Write two or three realistic prompts, the kind a user would actually type, including one near miss that should not trigger the skill.
2. Run each prompt with the skill installed and without it. Read the outputs, not just the final message.
3. Note what the skill changed. If a rule never changed an outcome, remove it. If the agent keeps making one mistake, find the reason and explain it in the skill.
4. Run `python3 scripts/validate.py --strict`.
5. Save the prompts as `evals/<skill>/trigger-queries.json` (three that should trigger, two near misses naming the skill that should win instead) and run `python3 scripts/routing_check.py`. A near miss must name a skill whose description names this one back, so an agent can tell them apart. If a new prompt cannot reach its skill, improve the description; record it with `--update` only when it is a limit of the lexical ranker, and say so in the commit.

## Review checklist

- Would a new reader know when to use this skill from the description alone?
- Does every rule say why?
- Is anything specific to a company, product, person or machine?
- Does it still work if the named example tool does not exist?
- Is there a way for the skill to cause damage (secrets, destructive commands, untrusted input)? If so, is there a confirmation step?
