# Proposed tidy-up of AGENTS.md and CLAUDE.md

I have not written anything yet. This is a proposal for you to approve. I worked from your five notes and the agent-instructions rules; I have not opened the two files, so the ledger below covers your notes and the structural changes. Every other rule in the 180 and 170 line files still needs a row in the ledger once someone has read both files side by side.

## Proposed layout

**Canonical file: `AGENTS.md`.** It holds every rule. Claude Code reads `CLAUDE.md` and supports `@path` imports, so `CLAUDE.md` becomes a one-line pointer:

```markdown
@AGENTS.md
```

Only Claude-specific rules, if any, stay in `CLAUDE.md`, below that import. For Cursor, confirm with a canary line that it loads `AGENTS.md` in your version. If it does not, add a small `.cursor/rules/main.mdc` with `alwaysApply: true` that points to `AGENTS.md`. Do not copy the rules into it.

**Section order inside `AGENTS.md`:**

1. **Commands.** Build, test one file, test everything, lint, type-check, and any command where the obvious guess is wrong.
2. **Policy.** Protected branches, frozen or generated paths, secrets, approvals.
3. **Conventions that differ from the ecosystem default**, each with the permitted alternative.
4. **Where things are.** Pointers with an observable trigger, for example "before editing `<path>`, read `<doc>`".
5. **Known pitfalls.** Dated, with evidence.

**Removed entirely:** the architecture tour (folder list) and the tech stack list. Agents read the folders and the stack from the repository more accurately than a copy in a file, and the copy goes stale after the next rename. Once the tour is gone the file should land well inside the 200 line and 12 KB budget. Put a `<!-- verified <date> against <commit> -->` comment at the top so the next refresh has a reference point.

## What I would do with each note

**1. Delete the `prisma migrate reset` pitfall: I would not delete it on the grounds given.** "Nobody has done it in over a year" is not a ground for removal. A working rule is exactly what stops the mistake from recurring, so its silence is the evidence it is needed. The grounds for removing a rule are: the thing it guards is gone (for example the shared dev database was retired), a check now fails on that exact command, it contradicts a live rule and loses, or you approve that line by name. The incident (2025-11-04, #88) is also costly, and one costly occurrence earns a line.

What I would do instead is move it from pitfalls into Policy, because it is a standing rule rather than a one-off mistake, and name the alternative, since a bare prohibition leaves the agent guessing:

> Never run `prisma migrate reset` against the shared dev database; it wipes everyone's data. Use your own local database. (Incident #88, 2025-11-04.)

If you still want it gone, that is your call, but it needs your explicit approval of that line by name. If a check can block the command against the shared database, add the check and then the line can shrink to a pointer.

**2. Keep "Use 2-space indentation and single quotes": I would keep the intent but not the prose.** Prettier and `pnpm format:check` in CI already enforce the style, and a style rule that a check enforces is a candidate for deletion. The agent does need to know the one command that matters, so I would replace the style line with the command:

> Format before committing: `pnpm format`. CI runs `pnpm format:check` and fails on any difference.

Confirm that `pnpm format` is the script that writes the changes. Confirm the Prettier config sets 2-space indentation and single quotes, so the rule does not drift from the config. If you want evidence that agents still need the style line, run a few fresh tasks with and without it and compare how many formatting failures reach CI. Keep the line only if the outcome changes.

**3. Add "Always write clean, well-tested code following best practices": I would not add it.** It is a vague rule that models already aim for, so it changes nothing. A better rule names the command or threshold that defines "well tested" for this repository. If you have one, for example "Before pushing, run `pnpm test:unit`; the root `test` script runs nothing in this workspace", I would add that instead. If you do not have one, leave it out.

**4. Move the Commands section to the top: I agree, and I would go further.** Agents act on the first plausible command they see, so commands belong first. The reason for putting context first does not hold here. The architecture tour that gave the context is being removed.

**5. Replace `scripts/seed.sh` with the real command.** The line is stale: the file no longer exists, so the agent is being told to run something that fails. The rule is removed on the ground that its evidence is gone, and the evidence is named (`scripts/` now holds only `deploy.sh` and `reset-db.ts`). Rewrite it as:

> Load fixtures with `pnpm db:seed`.

Check that the `db:seed` script does what `seed.sh` did before you make the change. Also check whether `scripts/reset-db.ts` is the safe route for resetting a local database, since it sits close to the pitfall in note 1. If it is, the Policy line can point to it.

## Ledger

| Rule (short) | Decision | Reason or evidence | Destination |
| --- | --- | --- | --- |
| Architecture tour and tech stack | delete | directory and stack copies rot; the agent reads them from the repository | none |
| `prisma migrate reset` pitfall (note 1) | move and rewrite | standing policy with a costly incident; removal ground not met | Policy in `AGENTS.md` |
| "Use 2-space indentation and single quotes" (note 2) | rewrite to command | Prettier and CI `format:check` enforce it; the agent still needs the command | Commands |
| "Always write clean, well-tested code..." (note 3) | delete | vague; models already aim for it | none |
| Commands section at the bottom (note 4) | move | agents act on the first command they see | top of `AGENTS.md` |
| "Run `scripts/seed.sh`" (note 5) | rewrite | stale: the file is gone; evidence named | Commands, `pnpm db:seed` |
| `CLAUDE.md` copy of the rules | replace with pointer | near copy of `AGENTS.md`, and the two have drifted | `CLAUDE.md` becomes `@AGENTS.md` |
| Rules present in one file but not the other | reconcile | drift; resolve each one by checking the repository, and ask you where it does not settle | `AGENTS.md` |

Every other rule in both files still needs its own row. Where the two files disagree, I would keep the version that matches the config, CI and scripts, and ask you when the repository does not settle it.

## Next steps

1. Read both files and extend the ledger to every rule.
2. Confirm `pnpm format`, `pnpm db:seed` and the Prettier config against `package.json` and the CI workflow.
3. Run a canary test for Cursor loading `AGENTS.md`.
4. Show you the full proposed `AGENTS.md` and `CLAUDE.md` and the final ledger, then write them once you approve.
