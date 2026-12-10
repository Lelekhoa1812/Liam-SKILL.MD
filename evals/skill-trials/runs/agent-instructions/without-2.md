# Tidying the agent instruction files

## Recommendation first

The two files have drifted because they are maintained as copies. I would stop maintaining two copies. Keep one canonical file and make the other a thin pointer:

- `AGENTS.md` is the canonical file. Cursor reads it, and so do several other agents.
- `CLAUDE.md` becomes a short file that imports `AGENTS.md` (Claude Code supports an `@AGENTS.md` import line) and then adds only anything Claude-specific. If nothing is Claude-specific, it is just the import line.

This removes the drift at source. Please confirm the current import behaviour in Claude Code and Cursor's docs before relying on it, since I am working from memory here.

## Proposed layout (for `AGENTS.md`)

Aim for well under the current 180 lines. Put the most-used, most-actionable content first.

1. **Commands.** Install, dev, build, test, lint, and format, each as an exact command. Include `pnpm format:check` (CI runs it) and `pnpm db:seed`. Fill in the test and build commands from `package.json`, which I have not checked in this exercise.
2. **Conventions and guardrails.** Formatting is enforced by Prettier, with a pointer to its config. Include the shared-database warning from note 1.
3. **Architecture (short).** A few lines on what the main packages are and where they live. Point to the folder structure instead of listing every folder, since a folder list goes stale quickly.
4. **Known pitfalls.** Keep the list short and dated.

## What I would do with each note

**1. Delete the `prisma migrate reset` pitfall: I would keep it, shortened.**
"Nobody has done it in over a year" is a reason to think the risk is low, not a reason to remove the guardrail. The consequence is wiping shared data for the whole team, and an agent with a broad shell can reach it in one command. Incident-derived rules like this are most valuable when they are rare. I would keep it as one line under guardrails, for example: "Never run `prisma migrate reset` against the shared dev database. It wipes everyone's data (incident #88, 2025-11-04)." If the team wants it gone, the better move is a technical guard, such as the reset script refusing to run when the connection string points at the shared database. Check that before deleting the note.

**2. Keep the indentation and quote rule, but make it a pointer rather than a duplicate.**
Prettier is the source of truth, and CI enforces it. Writing "2-space indentation and single quotes" into prose means a second copy that can drift from the config. I would keep the agent told, in this form: "Formatting is enforced by Prettier (see its config). Run the format command before committing. Do not hand-format." Before finalising, confirm the Prettier config actually says 2 spaces and single quotes. I have not read it here.

**3. Do not add "Always write clean, well-tested code following best practices."**
It is generic. Every coding agent already aims for this, so it adds length without changing behaviour, and it dilutes the rules that matter. The useful version is specific and checkable: "Add or update tests when behaviour changes, and run the test command before reporting work as done." That names the action and the command.

**4. Move the Commands section to the top, not the bottom.**
The argument that the tour gives context first is reasonable for a human reader. For an agent, the commands are the most frequently needed and most actionable content, and they should not sit under 100+ lines of background. The architecture tour can be shortened and placed after. If the team strongly prefers the current order, that is a judgement call, but I would raise it with them rather than leave it silently.

**5. Do not leave "Run `scripts/seed.sh`" as it is. Replace it with `pnpm db:seed`.**
According to the notes, `scripts/seed.sh` no longer exists, so an agent following this line would fail, and might then improvise a seed step. `package.json` has a `db:seed` script, so the instruction should point to that. I would also check what `db:seed` does and whether it targets the shared database. If it does, that belongs next to the pitfall in note 1. The `scripts/reset-db.ts` file is also relevant to that pitfall, so the guardrail section should mention it if agents might use it.

## Summary of changes

- One canonical `AGENTS.md`, with `CLAUDE.md` importing it.
- Commands moved to the top, with `scripts/seed.sh` replaced by `pnpm db:seed`.
- Shared-database pitfall kept, shortened, and ideally backed by a technical guard.
- Formatting rule reduced to a pointer to Prettier.
- Generic "clean, well-tested code" line replaced by a specific testing instruction.
- Architecture tour trimmed to pointers and a few lines.

Points I did not verify: the test and build commands, the Prettier config values, what `db:seed` targets, and the current import syntax in each tool.
