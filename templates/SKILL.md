---
name: your-skill-name
description: One or two sentences on what the skill does, then when to use it. Name the situations, phrases and file types that should trigger it, and be a little pushy so the agent does not skip it. At most 1024 characters.
---

# Your skill title

One short paragraph: the outcome this skill produces and why it matters. Explain the reasoning behind the key rules, not just the rules.

## When to use

- The situation that should trigger this skill.
- A second, different situation.
- A near miss it should not be used for.

## Workflow

1. First step, imperative and concrete.
2. Second step. When the skill needs a decision from the user, use your agent's structured question tool (for example `AskUserQuestion` in Claude Code or `AskQuestion` in Cursor); if none exists, ask one consolidated question in chat.
3. Third step.

## Rules

- A rule, followed by the reason it exists.
- Another rule.

## References

- [references/topic.md](references/topic.md): read this when <specific situation>.

## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
