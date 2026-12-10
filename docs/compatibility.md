# Compatibility

Every skill here is a folder with a `SKILL.md` file: YAML frontmatter (`name`, `description`) followed by Markdown instructions, with optional `references/` and `assets/` folders. That shape is shared by Claude Code, Codex, Cursor and OpenCode, so one skill folder works in all four without changes.

## Where each agent looks

Checked against each vendor's documentation on 2026-12-07. Folder lists change between releases, so confirm against the current docs if a skill does not appear.

| Agent | Project folders | User folders |
| --- | --- | --- |
| Claude Code | `.claude/skills/` | `~/.claude/skills/` |
| Codex | `.agents/skills/` (scanned from the working directory up to the repository root) | `~/.codex/skills/` has been used by Codex releases and is read by Cursor for compatibility; check the Codex docs for your version |
| Cursor | `.cursor/skills/`, `.agents/skills/` | `~/.cursor/skills/`, `~/.agents/skills/`, and `~/.codex/skills/` for Codex compatibility |
| OpenCode | `.opencode/skills/`, `.claude/skills/`, `.agents/skills/` | `~/.config/opencode/skills/`, `~/.claude/skills/`, `~/.agents/skills/` |

Sources: [Codex skills](https://developers.openai.com/codex/skills), [Cursor skills](https://cursor.com/docs/skills), [OpenCode skills](https://opencode.ai/docs/skills).

## Avoiding duplicates

Several agents read more than one folder. If you install the same skill into `~/.claude/skills` and `~/.agents/skills`, an agent that reads both may list it twice. The installer defaults to those two folders because together they cover all four agents. If your agent shows duplicates, install into one folder only:

```bash
scripts/install.sh --agent agents     # Codex, Cursor, OpenCode
scripts/install.sh --agent claude     # Claude Code, and OpenCode
```

## Portability rules the skills follow

| Rule | Why |
| --- | --- |
| Frontmatter has only `name` and `description` (optionally `license`, `compatibility`, `metadata`, `allowed-tools`) | Unknown keys can be rejected or ignored depending on the agent |
| `name` equals the folder name, lowercase with hyphens | Required by the shared skill format and used for matching |
| `description` is at most 1024 characters | The common upper limit across agents |
| Tool names appear only as examples, with a fallback | Tool names differ per agent (for example `AskUserQuestion` versus `AskQuestion`) |
| No subagents, slash commands or hooks are assumed | Not every agent has them |
| Detail lives in `references/`, linked from `SKILL.md` | Agents load the body first and read references only when needed |

## Rules and instructions files

Some agents also read an instructions file in the repository root. This repository ships:

- `AGENTS.md`: read by Codex, Cursor and OpenCode.
- `CLAUDE.md`: imports `AGENTS.md` for Claude Code.
- `.cursor/rules/repo-conventions.mdc`: an always-on Cursor rule that points to `AGENTS.md`.

## Testing a skill across agents

1. Install it for the agent (`scripts/install.sh --agent <name> --skill <skill>`).
2. Start a new session so the agent rescans its skills.
3. Ask for something the description should match without naming the skill, and check that it loads.
4. Confirm the result against the skill's own checklist.

## Team overrides

A project can add rules to an installed skill without forking it, through `.agents/overrides/<skill-name>.md` and one block in its own instructions file. See [team-overrides.md](team-overrides.md) for the convention, the protected rules an override cannot relax, and `scripts/overrides.py`, which checks the folder. Test each agent before relying on it, as described there.
