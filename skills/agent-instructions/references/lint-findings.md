# Linter findings

Read this when acting on `scripts/instructions_lint.py` output or silencing a false positive.

## Running it

```bash
python3 <skill-folder>/scripts/instructions_lint.py <repo>                   # discover and lint every instruction file
python3 <skill-folder>/scripts/instructions_lint.py <repo> --json            # machine-readable
python3 <skill-folder>/scripts/instructions_lint.py AGENTS.md CLAUDE.md --root <repo>
python3 <skill-folder>/scripts/instructions_lint.py <repo> --fail-on error   # warnings do not fail, for CI
```

Exit 0 when nothing at or above `--fail-on` was found, 1 when something was, 2 for a usage or input error (no instruction files, a missing path, unreadable text). It reads files only and never runs the commands it checks.

## Findings

| Code | Level | Meaning | Usual fix |
| --- | --- | --- | --- |
| `size` | error | A file is over `--max-lines` (200) or `--max-bytes` (12000). | Cut lines that do not change behaviour; move folder-only rules behind a trigger. |
| `size-total` | error | Files that load in every session add up to more than `--max-total-bytes` (24000). | Turn duplicate files into pointers; scope rules to paths. |
| `missing-path` | error | A path in a code span, link, `@import`, `cd` or script argument does not exist. | Fix the path or delete the line. |
| `missing-script` | error | `npm run`, `pnpm`, `yarn`, `bun run`, `make`, `uv run`, `poetry run`, `pdm run`, `hatch run` or `poe` names a script or target that no `package.json`, `Makefile` or `pyproject.toml` defines. Suggests the closest name. | Use the real script name; verify it runs. |
| `contradiction` | error | An always-style and a never-style rule share most of their subject. | Keep one, or scope each to its folder. |
| `duplicate-rule` | warning | The same rule appears twice, in one file or across files. | Keep it once, in the canonical file. |
| `duplicate-file` | warning | Half or more of a file's rules repeat another file. | Replace the file with a pointer. |
| `several-canonical` | warning | More than one root file holds substantial rules. | Pick one canonical file. |
| `no-reason` | warning | A rule with never, always, must, only or do not gives no reason. | Add the reason in a clause, or a link to the incident. |
| `vague` | warning | "properly", "best practices", "as needed" and similar, with no command or example in the rule. | Name the check or the threshold, or delete. |
| `no-commands` | warning | A root file with 20 or more lines names no build, test or lint command. | Add a Commands section at the top. |
| `commands-late` | warning | The first command appears after 40% of the file. | Move commands to the top. |
| `undated-pitfall` | warning | A list item under a pitfalls, gotchas, lessons or known-issues heading has no date or no evidence. | Add the date and the PR, issue, commit or transcript. |

## Limits

- Paths are checked against the working tree, so an ignored file that exists only on some machines (a local `.env`) is not reported; files named `.env*` and paths in "never commit X" rules are skipped on purpose.
- A slash-separated word with no extension (`origin/main`, `owner/repo`) is judged only when its first folder exists, to avoid flagging branch and repository names.
- Scripts are looked up across every `package.json` in the repository, so a script defined in the wrong package is not caught.
- Commands are read only from code spans and shell code blocks, not from plain prose.
- Contradiction and duplicate detection compare words, not meaning. Treat them as prompts to read both lines.

## Silencing a false positive

Add an HTML comment on the line or the line above, naming the codes:

```markdown
<!-- instructions-lint: ignore missing-path -->
- After `make report`, open `out/report.html`; it is built on demand, so it is absent from a fresh checkout.
```

Without codes it silences every finding on that line. Prefer fixing the line; silence only what you have checked by hand.
