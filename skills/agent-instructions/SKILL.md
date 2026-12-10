---
name: agent-instructions
description: "Sets up, audits, refreshes and prunes a repository's agent instruction files (AGENTS.md, CLAUDE.md, GEMINI.md, .cursor/rules, copilot-instructions and similar) so coding agents work well. Keeps only rules that change agent behaviour, each with its reason; puts build, test and lint commands first; turns checkable rules into tests, lint rules, hooks or CI steps; records observed agent mistakes as dated pitfalls with evidence; keeps one canonical file with thin pointers within a size budget; tests a rule by running a task with and without it; splits long specs into an indexed folder. Includes a linter for stale paths, missing scripts, duplicates, contradictions and vague rules. Use when the user asks to write, trim, audit or sync agent instructions, says an agent keeps making the same mistake in a repo, or has a doc too long for agents. For writing a reusable skill use skill-authoring; for one user's preferences across sessions use auto-learning; for editing prose for clarity use plain-technical-writing."
---

# Agent instructions

An instruction file is read at the start of every session, so every line is paid for every time, and the more lines there are the less reliably any one of them is followed. A stale line is worse than none: agents act on it with confidence. The job is a short file of rules that change what an agent does, each true today, each with its reason, and as many of them as possible turned into checks that fail loudly. `scripts/instructions_lint.py` finds the mechanical problems; the judgement calls are below.

## When to use

- Creating `AGENTS.md`, `CLAUDE.md`, `.cursor/rules/*.mdc`, `.github/copilot-instructions.md` or similar for a repository.
- Trimming, auditing or refreshing existing instruction files, or reconciling several that disagree.
- An agent made a mistake in this repository and the user wants it not to happen again.
- A spec, PRD or manual is too long for agents to read well and needs an index or a split.

## When not to use

- Writing a reusable skill for many repositories: use [skill-authoring](../skill-authoring/SKILL.md).
- Remembering one person's preferences across their sessions and projects: use [auto-learning](../auto-learning/SKILL.md). Personal habits belong in that user's own config, not in a committed file.
- Making prose clearer without changing what it requires: use [plain-technical-writing](../plain-technical-writing/SKILL.md).
- Changing how one installed skill behaves in this project: keep the extra rules in `.agents/overrides/<skill-name>.md` rather than in the root file, and add only the short block that tells agents to read them. Where the skill library provides a team-overrides convention and checker, follow it.

## Authority

- Reading files, running the linter and drafting changes need no permission.
- Show the full proposed file and a ledger (below) before writing; write only after the user agrees. Use your agent's structured question tool (for example `AskUserQuestion` in Claude Code or `AskQuestion` in Cursor); if none exists, ask one consolidated question in chat. Reason: these files steer every future session, including other people's.
- Never delete a rule a person wrote without one of the grounds under [Removing a rule](#removing-a-rule). Never commit unless asked.

## Workflow

1. **Inventory.** List every instruction file at any depth with its size, and whether it loads always or only for some paths. Run the linter:
   ```bash
   python3 <skill-folder>/scripts/instructions_lint.py <repo> --json
   ```
   `<skill-folder>` is the folder this SKILL.md is in. Exit 0 clean, 1 findings, 2 input error. Finding codes and false-positive handling are in [references/lint-findings.md](references/lint-findings.md).
2. **Pick the canonical file.** One file holds the rules (usually `AGENTS.md`, since most agents read it). Every other file becomes a pointer. See [references/file-layout.md](references/file-layout.md).
3. **Gather the commands.** Read `package.json`, the `Makefile`, `pyproject.toml`, CI workflows and the contributing guide. Record the exact commands to build, test one file, test everything, lint and type-check, and verify each against the script that defines it. Run a command if it is cheap and safe; otherwise mark it unverified.
4. **Interview for what no file records.** Which mistakes agents repeat here, which paths are off limits, which commands have a catch, what a local term means. Never ask the user to confirm something a config file already states.
5. **Settle every existing rule in a ledger**: keep, rewrite, move to a check, move behind a trigger, or delete with a named ground. See [references/what-earns-a-line.md](references/what-earns-a-line.md).
6. **Write in the order below**, show the file and the ledger, then write on approval.
7. **Re-run the linter** until it exits 0 or every remaining finding is explained.

## File order

1. **Commands**: build, test (one file and all), lint, type-check, and any command where the obvious guess is wrong. Agents need these most often and act on the first plausible command they see.
2. **Policy**: protected branches, frozen or generated paths, secrets, approvals.
3. **Conventions that differ from the ecosystem default**, each with the permitted alternative.
4. **Where things are**: pointers with an observable trigger ("before editing `db/migrations/`, read `docs/db.md`").
5. **Known pitfalls**, dated, with evidence.

Omit an empty section. No directory tour, stack list or history: the agent reads those more accurately from the repository, and copies rot.

## Writing a rule

- **One rule, one reason.** "Run `pnpm test:unit`, not `pnpm test`: the root `test` script runs nothing in this workspace." A reason lets an agent handle cases the rule does not list, and lets the next maintainer tell when it has expired.
- **Name the alternative with every prohibition.** "Never call the database client directly; go through `src/repos/`." A bare "don't" leaves the agent guessing.
- **Prefer a check to prose.** If a test, lint rule, type, pre-commit hook or CI step can fail on the violation, build it, plant a violation to see it fail, then shorten the rule to a pointer at the check. A check works on every agent and every person, and it never drifts out of date silently.
- **No vague words.** "Handle errors properly" and "follow best practices" change nothing; models already aim for that. Replace with the command, threshold or example that defines it, or drop the line.

## Pitfalls from observed mistakes

Record a pitfall only from a mistake that happened: a transcript, a reverted commit, a review comment, the user's memory of it. A trap found by reading the code is a question to ask, not a rule. Format:

```markdown
- 2026-03-14: agents ran `pytest` from the root, which skips `services/api` (separate rootdir); run `make test-api`. Seen in PR #412.
```

One occurrence is a note; a repeat or a costly one earns a line. If a check can prevent it, propose the check instead. Details in [references/pitfalls-and-upkeep.md](references/pitfalls-and-upkeep.md).

## Removing a rule

Remove a rule only when it is stale (its path or command is gone; name the evidence), a check now fails on the violation it names, it contradicts another live rule and loses, or the user approves that line by name. "Nothing has gone wrong lately" is not a ground: a working rule erases the evidence that it is needed. "An agent could work it out" is not a ground on its own either. Approving a rewritten file does not approve the deletions inside it; list them separately.

## Size budget

Default: 200 lines and 12 KB per file, 24 KB across everything that loads always (the linter's defaults). Over budget, cut the weakest lines or move them behind a path or task trigger; do not raise the budget. A file someone else wrote may stay over budget if no ground removes more: show the user and let them choose.

## Test a rule's value

When it is unclear whether a rule helps, run the same task with and without it, in fresh sessions, several times each, and compare against criteria written before the runs. Keep the rule only if the outcome changes. Safety, permission and legal rules stay regardless until a check enforces them, because sample tasks may never exercise them. Method and costs: [references/ablation.md](references/ablation.md).

## Long documents

When agents read only the start of a long spec or miss facts in it, give it a contents list near the top or split it by headings into a folder with an index, keeping the original as the source of truth:

```bash
python3 <skill-folder>/scripts/doc_shard.py outline <doc.md>
python3 <skill-folder>/scripts/doc_shard.py split <doc.md> --level 2
python3 <skill-folder>/scripts/doc_shard.py check <doc-folder>
```

`split` refuses a cut that does not join back into the original byte for byte, and never cuts at a heading inside a code block. When to split, anchors and upkeep: [references/long-documents.md](references/long-documents.md).

## References

- [references/what-earns-a-line.md](references/what-earns-a-line.md): read when deciding whether a rule belongs, rewriting a vague rule, or settling the ledger.
- [references/file-layout.md](references/file-layout.md): read when choosing the canonical file, writing pointer files, adding a nested file, or checking which files an agent loads.
- [references/pitfalls-and-upkeep.md](references/pitfalls-and-upkeep.md): read when recording a mistake, refreshing after code changes, or auditing an old file.
- [references/ablation.md](references/ablation.md): read when testing whether a rule or section changes outcomes.
- [references/lint-findings.md](references/lint-findings.md): read when acting on linter output or silencing a false positive.
- [references/long-documents.md](references/long-documents.md): read when a document is too long for agents or when maintaining a split.
- [references/sources.md](references/sources.md): read to see which documentation backs a rule.

## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
