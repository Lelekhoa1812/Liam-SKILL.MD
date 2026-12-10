# The ledger and the gate

Read this when building the ledger, choosing the unit size, recording statuses, or putting the gate in CI.

## What a unit is

Pick the smallest thing that one batch converts and one reviewer can judge.

- **Per file** (`--per file`, the default). One row per file that matches. Good for most sweeps: a file is usually converted in one go, and ids stay stable however much the file is edited.
- **Per match** (`--per match`). One row per matching line. Use it when a file holds many call sites that need different handling, or when exceptions are individual calls inside an otherwise converted file. The id is the path plus a short hash of the line's text, so it survives lines moving up or down. Editing the line itself gives it a new id: the old row shows as having no remaining match, and the edited line appears as `new`. That is the honest outcome, because the edited line has not been reviewed.
- **Per module or service.** The script does not model these directly. Run one ledger per module, or use per-file units and read `report --depth N` for the module view.

Patterns match one line at a time. For a usage that spans lines (a call whose arguments wrap), match the part that is always on one line, such as the function name and the opening bracket.

## Statuses

| Status | Meaning | Needs | Gate |
| --- | --- | --- | --- |
| `pending` | in the inventory, not started | | fails |
| `new` | found by a later scan, not in the first inventory | | fails |
| `in-progress` | a batch is converting it | reason | fails |
| `blocked` | cannot convert until something named happens | reason | fails |
| `skipped` | deferred out of this pass; still work left | reason, owner | fails |
| `exception` | keeps the old usage on purpose | reason, owner, optional `--until` | passes while it has both and has not expired |
| `done` | no remaining match and its batch passed | reason | passes |

Every `set` needs `--reason`, so the history explains each change. `skipped` stays open at the gate on purpose: deferring work does not finish it. When a unit is meant to stay old for good, make it an `exception` and give it a review date with `--until`; the gate fails once that date passes, which forces someone to look again.

## What each subcommand catches

- `init` refuses to overwrite an existing ledger (that would discard every status) unless `--force`. It warns when the pattern matches nothing, because an empty inventory is more often a wrong root or glob than a finished change. It never counts ledger files, which contain the old usages as text.
- `scan` adds usages that appeared since the inventory as `new`, reopens a `done` unit that matches again (someone reverted it or merged an old branch), and lists units with no remaining match. It marks those `done` only with `--mark-done`. Review them first: a unit can stop matching because the code was converted, or because it now reaches the old thing through an alias the pattern does not know.
- `set --status done` re-runs the search and refuses while the unit still matches. `--force` overrides it; use that only when the match is a false positive, and say so in the reason.
- `report` gives counts per status and per directory (`--depth` picks how many folder levels), then lists every exception, blocker and skip with its owner and reason. Use the per-directory view to pick the next batch and to hand units to their owners.
- `gate` exits 1 while any unit is open, while an exception lacks an owner or reason or has expired, or while the pattern matches anywhere that is not covered by an allowed exception, including usages the ledger has never seen. `--json` gives the findings for a CI summary.

## Formats

Choose JSON or CSV by the file extension, or `--format`.

- JSON keeps the full history of every unit and diffs well in review. Use it by default.
- CSV opens in a spreadsheet for a team that assigns owners there. The first line is `# meta: {...}` with the pattern and globs; keep it when editing. History is a JSON list in the last column.

The root is stored relative to the ledger file, so the ledger works from any working folder and in CI. Pass `--root` to search a different checkout.

## In CI

Run the gate as a required check only at the end, or it blocks every pull request while the change is in flight. During the change, run the ban rule (see [rewrite-and-batches.md](rewrite-and-batches.md#block-new-old-style-usages)) as the required check and `report` as an informational step. At cut-over, make `gate` required.

```bash
python3 <skill-folder>/scripts/unit_ledger.py gate --ledger <change>.json --json > gate.json
```

Exit codes: 0 the end state holds, 1 findings, 2 the ledger or pattern could not be read.

## A worked ledger, mid-change

```text
212/240 done
by status: pending 9, blocked 3, done 212, exception 6, new 2, skipped 8
by directory:
  services/billing: done 61, exception 6
  services/search: done 40, pending 9, new 2  (11 open)
  tools: done 11, blocked 3, skipped 8  (11 open)
exception services/billing/export.ts: owner billing-team until 2027-03-31: downstream parser reads the old line format
blocked tools/replay.ts: owner -: waits on the new logger supporting synchronous flush
```

Read it as: search is the next batch; the two `new` units mean someone added old usages, so the ban rule is missing or has a hole; tools needs a decision on its eight skips; billing's exceptions keep the old logger alive, so the old module stays until they expire or are converted.
