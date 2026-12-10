# File layout: one canonical file, thin pointers

Read this when choosing which file holds the rules, writing pointer files for other agents, adding a nested file, or checking what an agent actually loads.

## Which files agents read

Agents differ in the file names they look for and in whether they read nested files. The table is a starting point; loading behaviour changes between versions, so confirm against each agent's current documentation and with the canary test below.

| File | Typically read by | Notes |
| --- | --- | --- |
| `AGENTS.md` (root and nested) | Many coding agents | The widest-read name; a good default for the canonical file. |
| `CLAUDE.md` | Claude Code | Supports `@path` imports, so a pointer can pull in `AGENTS.md`. |
| `GEMINI.md` | Gemini CLI | The context file name is configurable; it can be set to read `AGENTS.md`. |
| `.cursor/rules/*.mdc` | Cursor | Frontmatter decides loading: `alwaysApply: true`, `globs` for paths, or a `description` the agent matches. |
| `.github/copilot-instructions.md`, `.github/instructions/*.instructions.md` | GitHub Copilot | Path-scoped files use `applyTo` in frontmatter. |
| `.windsurf/rules/`, `.clinerules` | Other editors | Check each tool's docs. |

## One canonical file

Put every rule in one file, usually the root `AGENTS.md`. Every other file is a pointer:

- Where the agent supports imports, the pointer is one line: `@AGENTS.md`. The content loads as if it were written there.
- Where it does not, a symlink to `AGENTS.md` works on most systems. Windows checkouts without symlink support get a text file holding the path instead, so test it there if the team uses Windows.
- A pointer that only says "read AGENTS.md" is the weakest option: the agent must choose to open it, and often does not. Use it only when nothing else works, and say so.

Two files that both hold rules drift apart within weeks, and the agent that reads the stale one acts on it. When a tool needs something only it understands (a Cursor glob, a Copilot `applyTo`), keep that file to the tool-specific part and point to the canonical file for the rest.

In a repository you do not own, keep its existing layout and file names. Propose pointer files; do not impose them.

## Nested files

A nested `AGENTS.md` in `services/api/` is worth it only when all of these hold:

- its rules apply only inside that folder;
- there are enough of them to matter (a handful of lines is not a file);
- moving them out materially shrinks the root file;
- every agent the team uses is confirmed to load it when working there.

Several agents build their instruction set once at session start, from the root down to the starting folder. A session started at the root that later edits `services/api/` may never load `services/api/AGENTS.md`. When loading is unconfirmed, keep the rules at the root as path-qualified lines: "In `services/api/`: run `make test-api`; `pytest` at the root skips it." Keep a rule at the root regardless when breaking it in the subfolder breaks something outside it.

A nested file adds rules for its folder. It never relaxes a root safety, permission or review rule; raise that with the owner instead. List each nested file in the root file's "Where things are" so it is found even by an agent that does not load it.

## Canary test for loading

To confirm an agent loads a file, add a harmless, unique line to it (for example "Canary: the build mascot is a heron."). Start a fresh session from the folder a real task would start in, and ask what instructions apply and what the mascot is, without letting it open files. If it cannot answer, the file is not loaded for that starting point. Remove the canary afterwards. This tests the loading path the team actually uses, which documentation alone cannot.

## Repository or user config

The committed file holds what the whole team needs, versioned with the code it describes. Two things belong in each user's own agent config instead: rules they apply to every project, and personal preferences (tone, commit style, editor habits) that are theirs rather than the team's.
