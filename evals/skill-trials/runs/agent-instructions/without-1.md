# Tidying the agent instruction files

## Proposed layout

The two files have drifted because both hold the same content. I would stop maintaining two copies. Make `AGENTS.md` the single source of shared instructions, since Cursor reads it natively and it is the cross-tool convention. Reduce `CLAUDE.md` to an import of `AGENTS.md` plus any Claude Code-only notes. Claude Code supports importing another file from `CLAUDE.md` with `@AGENTS.md`. Confirm this against the Claude Code version the team uses before relying on it, because I am working from memory here.

Within the shared file, I would order the sections as follows:

1. **Commands.** Move this to the top. Agents act on commands more than on anything else in the file, so they should be easy to find.
2. **Code style and formatting.** Prettier, 2-space indentation, single quotes, and the `pnpm format:check` gate.
3. **Architecture.** The folder list and tech stack, trimmed to the parts that change how an agent should work (where code lives, which package owns what). Drop anything that can be read straight from the tree.
4. **Pitfalls and guardrails.** Short, dated where useful, and only for things that can still go wrong.
5. **Before you finish.** The checks to run (tests, typecheck, format check) and what to report.

Target roughly 100 lines in total, down from about 180. Keep the two tools' files in sync by construction, not by hand.

## What I would do with each note

**1. Delete the `prisma migrate reset` pitfall.** I would push back on full deletion. "Nobody has done it in a year" shows the incident is rare, not that the risk is gone. A destructive command that wipes a shared database is exactly what an agent might run if it sees a reset script or a test failure that looks like a schema problem. The cost of keeping it is one line. I would keep a short guardrail, for example "Do not run destructive database commands such as `prisma migrate reset` against the shared dev database," and drop the incident date and number, which belong in the incident log rather than the agent file. If the team still wants it gone, that is their call, but I would flag the risk when they decide.

**2. Keep the 2-space and single-quote rule.** Keep it, and make it more useful. Name the tool and the gate: "Formatting is Prettier (2-space indentation, single quotes). Run `pnpm format:check` before finishing; CI runs it too." The rule itself is already enforced, so the value of the note is that agents do not waste a CI cycle, which is a fair reason to keep it.

**3. Do not add "Always write clean, well-tested code following best practices."** This line gives the agent nothing it can act on. Every agent already tries to do this, so it does not change behaviour, and it spends space that should go to specifics. The useful version is concrete: which test command to run, and whether new behaviour needs a test. For example: "Add or update tests for changed behaviour, and run `pnpm test` before reporting the task as done." If the team wants a quality expectation, say what it means in this repo.

**4. Move the Commands section to the top, not the bottom.** I would not keep it at the bottom. The argument that the tour gives context first is reasonable for a human reader, but agents often read the top of the file and act on what they find, and they need the commands before they need the folder list. A short Commands block at the top costs little and gives the most practical benefit. The architecture tour can stay below it.

**5. Do not leave the seed line as it is.** It is now wrong. `scripts/seed.sh` no longer exists, since `scripts/` holds only `deploy.sh` and `reset-db.ts`. The current entry point appears to be the `db:seed` script in `package.json`. I have not checked the script body, so before writing the new line the team should confirm what `db:seed` runs and whether it needs a particular environment. The replacement would read: "Load fixtures with `pnpm db:seed`." This should also be checked against the existing guidance about the shared database, because a seed command that touches shared data would tie into note 1.

## Summary

Keep one shared source and a thin `CLAUDE.md` wrapper, put Commands first, correct the seed command, keep the formatting rule with its gate, and replace the generic quality line with a concrete test expectation. On note 1, I would keep a one-line guardrail rather than delete it outright. I have not run any commands or opened any files for this answer, so the specific facts about `db:seed` and the Claude Code import syntax should be confirmed before the files change.
