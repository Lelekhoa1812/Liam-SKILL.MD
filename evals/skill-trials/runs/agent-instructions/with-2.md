# Tidying the agent instruction files: proposal

Short answer: the two files should become one canonical `AGENTS.md`, with `CLAUDE.md` reduced to a pointer. Commands go to the top. The architecture tour goes. Of the five notes, I would act on two as written (the Prettier line is reworked, and the `scripts/seed.sh` line is rewritten), keep the prisma pitfall rather than delete it, and drop the generic "clean, well-tested code" line. I have not changed any file. This is a proposal for approval.

## Proposed layout

**`AGENTS.md` (canonical, the only file that holds rules)**

1. **Commands**, first. Build, test one file, test all, lint, type-check, and `pnpm format:check` before pushing. Each command is taken from `package.json` and marked verified or unverified. The seed command is `pnpm db:seed`, which replaces `scripts/seed.sh`.
2. **Policy**. The prisma rule, kept with its incident reference: "Never run `prisma migrate reset` against the shared dev database; it wipes everyone's data (incident #88, 2025-11-04)."
3. **Conventions that differ from the default**. Only those the tools do not already enforce. Formatting is not in this list because Prettier owns it.
4. **Where things are**. Only observable triggers, such as "before changing `<path>`, read `<doc>`". No folder list and no stack list.
5. **Known pitfalls**. Dated entries with evidence. Omit the heading if it is empty.

Put a `<!-- verified YYYY-MM-DD against <commit> -->` comment at the top so the next refresh knows what to check.

**`CLAUDE.md`** becomes a single line, `@AGENTS.md`. Claude Code loads the import as if the content were written in `CLAUDE.md`, so the two files cannot drift again. Any Claude-only rule that exists today would stay in `CLAUDE.md` below the import, but I would expect there to be very few.

**Cursor.** Cursor's loading behaviour needs checking rather than assuming. If it reads root `AGENTS.md`, nothing more is needed. If not, add one `.cursor/rules/` file with `alwaysApply: true` that holds the same content or points to it. Confirm with a canary line in a fresh Cursor session before relying on it.

No nested `AGENTS.md` files for now. The file is short enough that a split would add loading risk without shrinking much.

## What I would do with each note

**1. Delete the prisma pitfall. Keep it instead, moved to Policy.**
The stated ground ("nobody has done it in over a year") is not one of the grounds for removing a rule. A rule that works prevents the failure that would show it is needed, so a quiet year is evidence the rule is working, not that it is dead. Deletion needs one of these grounds: the path or command it guards is gone (the shared dev database or the reset command has been retired, which I cannot confirm from these notes), a check now fails on that exact violation, another live rule contradicts it and loses, or the owner approves that line by name. If the team wants it gone, the owner should approve that deletion by name, and the deletion should be listed separately from the rest of the rewrite.
A better long-term option is a check. For example, have the reset path refuse to run when the database URL points at the shared dev database. If that check lands, the line shrinks to a pointer or goes.

**2. Keep the indentation and quote style, but not as prose. Replace it with a pointer to the tool.**
This is a style a formatter enforces, and the rules say such style belongs in the tool's config, not in prose. The prose copy goes stale when the config changes, and it duplicates a check that already fails in CI. The agent still gets the message through the Commands line, `pnpm format:check` before pushing, and the Prettier config carries the actual values. Before removing the prose, confirm that the Prettier config really sets two-space indentation and single quotes, and that CI runs `format:check` over the files agents edit. If either is false, the rule is not enforced and should stay until it is.

**3. Do not add "Always write clean, well-tested code following best practices."**
It is vague and changes nothing. The model already aims for it, so it is paid for on every session and teaches nothing. If the team wants a specific practice, name the command or the threshold that defines it, for example "before pushing, run `pnpm test:unit`" (which is already in Commands). Otherwise leave the line out.

**4. Move the Commands section to the top, and delete the architecture tour from both files.**
Agents act on the first plausible command they see, so commands belong first. The tour does not give context that an agent needs. It is a folder list and a stack list, which an agent reads more accurately from the repository itself, and which goes stale after the next rename. Deleting it is the cheapest way to stop the two files drifting apart. If a specific area needs a reader's attention, use a trigger pointer in "Where things are" instead.

**5. Do not leave `scripts/seed.sh` as it is. Rewrite it to `pnpm db:seed`.**
The path no longer exists. This is a stale line, and agents act on stale lines with confidence, so it is worse than no line. The rewrite should check `package.json` first to confirm what `db:seed` runs, and whether it is the same fixture load. The rewrite is a rewrite, not a deletion, so it does not need approval by name. The deletion of `seed.sh` itself is not a rule removal.

## Other notes on the ledger

- **`scripts/reset-db.ts`** is in the scripts folder and sounds close to the prisma pitfall. If it is a reset command, its caveat belongs under Commands or Policy, and it should be checked against the policy line so the two do not contradict each other.
- **The two files have drifted.** Each rule in the copy that differs should be resolved on its own evidence: keep the one that matches the repository, and delete the other with the evidence. Where the repository does not settle it, ask the owner rather than merging both versions.
- **Verification.** I have not run any commands or opened the repository. The command lines, the Prettier values, the `db:seed` behaviour and the Cursor loading behaviour are all unverified and should be checked before the files are written.

## Ask before writing

Show the team the full proposed `AGENTS.md`, the `CLAUDE.md` pointer and the ledger above. Write only once they agree. The prisma deletion needs the owner's name against it, if they still want it deleted after reading the reasoning.
