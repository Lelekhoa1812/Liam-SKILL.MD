# Agent instructions for this repository

This repository is a library of portable agent skills. These rules apply to any coding agent working here (Claude Code, Codex, OpenCode, Cursor and others).

## Git attribution: never add it

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only.

Before pushing, run `git log -1 --format=%B` and confirm there is no trailer and no agent name. If one slipped in, follow the `git-commit-hygiene` skill to fix it before the commit is pushed. A `commit-msg` hook in `.githooks/` rejects these lines; enable it once per clone with `git config core.hooksPath .githooks`.

## Layout

```text
skills/<name>/SKILL.md      one folder per skill; the folder name equals the `name` field
skills/<name>/references/   detail loaded on demand, linked from SKILL.md
skills/<name>/assets/       templates and files used in output
scripts/validate.py         the repository checks (also run in CI)
scripts/install.sh          installs skills into each agent's skills folder
docs/                       compatibility notes and the authoring guide
evals/<name>/               evaluation kits for a skill (deliberately vulnerable practice apps, scorers); never installed
templates/SKILL.md          starting point for a new skill
```

## Working rules

1. **Portable frontmatter only.** `SKILL.md` frontmatter holds `name` and `description` (optionally `license`, `compatibility`, `metadata`, `allowed-tools`). The description is at most 1024 characters and says what the skill does and when to use it.
2. **Every skill ends with the `## Git attribution` section**, word for word as in `templates/SKILL.md`. `scripts/validate.py` enforces this.
3. **No private identifiers.** Skills are brand-neutral: no company, client, product or personal names, no internal URLs, no absolute local paths, no email addresses, no secrets. Use placeholders such as `<project>` and `<production-url>`.
4. **Do not rely on one agent.** Name a tool as an example only ("for example `AskUserQuestion` in Claude Code or `AskQuestion` in Cursor") and always give a fallback for agents without it.
5. **Keep `SKILL.md` under 500 lines.** Move detail into `references/` and link each file with a line that says when to read it.
6. **Stage files by name.** Never `git add -A` or `git add .`. Leave other people's uncommitted changes alone.

## Before you commit

```bash
python3 scripts/validate.py
```

It must pass with no errors. Update the catalog in `README.md` and add a line to `CHANGELOG.md` when you add or change a skill.
