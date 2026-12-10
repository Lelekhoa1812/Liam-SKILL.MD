# Trace notes format

Read this when writing or fixing a notes file, or when `scripts/anchor_check.py` reports a finding you do not understand. The format is plain Markdown so it can live in a pull request, an issue or a docs folder.

## Layout

```text
# Trace: <the question, as a title>

Question: <one sentence>
Revision: <commit the anchors refer to, from git rev-parse --short HEAD>
Entry: <the observable starting point: route, command, job, event, test>
Scope: <what is in and out>

## Answer            2 to 4 sentences of prose; the mechanism first
## Path              the claims, in the order the request travels
## Where static reading breaks   dynamic edges, each with its anchor
## Impact            optional: callers, data written, contracts (see change-impact.md)
## Open questions    what you could not establish, each with the check that would settle it
```

Only `Revision:` is required by the checker. The other headings are a convention that makes notes from different people comparable.

## Claims

Every bullet, numbered item and table body row is a claim. Prose paragraphs are not checked, so keep facts out of them: the Answer section summarises claims that are listed below it.

- **One fact per claim.** A claim that mixes something you read with something you ran cannot carry one mark; split it.
- **Start with a mark**: `[read]`, `[run]`, `[inferred]` or `[open]`. In a table, a cell that holds only the word (`read`) also counts.
- **Cite the lines that show it**: `path:line` or `path:start-end`, relative to the repository root. `path:line:column` is accepted and the column ignored. Keep a range under 60 lines; a range that covers a whole file proves nothing a reader can check quickly.
- **Put symbols in backticks** and cite lines that contain them. The checker looks for each backticked identifier in the cited lines; if it is not there, the code moved, was renamed, or the anchor points at the wrong place. Commands and routes in backticks (anything with a space or a slash) are not treated as symbols.
- **Claims of absence name the search.** "No other callers" must say what was searched (`git grep -n issue_refund`, find-references in the editor) and which dynamic paths were ruled out, because a search can only show what it searched.

## Marks

| Mark | Means | Needs |
| --- | --- | --- |
| `[read]` | Seen in the code or configuration at the named revision | An anchor to the lines |
| `[run]` | Observed while the code executed: a test, a request, a log line, a breakpoint | An anchor, and what was run or observed |
| `[inferred]` | Reasoned from what was read, not seen directly | An anchor to the evidence, hedged wording, and the check that would confirm it |
| `[open]` | A question the trace could not answer | Nothing; anchors optional |

Items under a heading such as Open questions, Unknowns or Next checks need no mark and no anchor.

## What the checker reports

| Finding | Fix |
| --- | --- |
| `no-mark`, `unknown-mark`, `mixed-marks` | Give the claim exactly one of the four marks; split mixed claims |
| `unanchored` | Add the lines that show the claim, or move it to Open questions |
| `bad-path` | The file is missing, a directory or outside `--root`; check the path and the root |
| `absolute-path` | Cite the path relative to the repository root |
| `out-of-range`, `bad-range` | The file is shorter than the anchor, or the range is reversed; re-read the file at the revision |
| `wide-range` | Narrow the anchor to the lines that show the claim |
| `duplicate-anchor` | The same or overlapping lines cited twice in one claim; keep one |
| `stale-symbol` | The backticked symbol is not in the cited lines; find where it now lives and update the anchor |
| `inferred-certain` | An inferred claim says "always", "guarantees", "confirmed" and similar; hedge it, or confirm it and change the mark |
| `inferred-no-check` | Say what would confirm it: a test, a breakpoint, a query, a log |
| `run-no-evidence` | Name the command, test, request or log that showed it |
| `absence-unbacked` | Name the search and the dynamic paths ruled out |
| `duplicate-claim`, `no-claims`, `no-revision` | Remove the repeat; write claims as list items; add `Revision: <commit>` |

## Example

```markdown
# Trace: what happens when a customer cancels an order

Question: Does cancelling an order refund the payment, and when?
Revision: 3f2c9ab
Entry: POST /orders/{id}/cancel
Scope: the API service and its worker; the payment provider is out of scope.

## Answer

Cancelling marks the order cancelled and publishes a refund request in the same call. The refund itself happens later, in a worker this trace read but did not run.

## Path

- [read] `register_routes` maps the cancel URL to `cancel_order`, app/routes.py:3-6.
- [read] `cancel_order` loads the order and calls `require_owner` before any write, app/orders/views.py:4-7.
- [read] `mark_cancelled` saves the status, then `publish` sends `refund.requested`, app/orders/service.py:4-7.
- [run] `python -m pytest tests/orders/test_cancel.py -k refund` passed and the captured log showed one `refund.requested` message, app/orders/service.py:7.
- [inferred] The refund worker probably consumes `refund.requested`, since the queue config names it at config/queues.yaml:2; confirm by starting the worker locally and watching its consumer log.

## Where static reading breaks

- [read] The worker looks handlers up by name in `HANDLERS`, so a text search for callers of `issue_refund` finds only the string, app/worker/dispatch.py:1-6.

## Open questions

- Which worker version runs in production; the deploy manifests are not in this repository.
```

Run it from the repository root:

```bash
python3 <skill-folder>/scripts/anchor_check.py notes/cancel-order.md --root .
```

Exit 0 means every claim is marked and anchored and every anchor still shows its symbols. Exit 1 lists findings with the notes line number. Exit 2 means the notes file or root could not be read. `--json` gives a machine-readable report with counts per mark; a trace that is almost all `[inferred]` is a guess with citations.

## Limits

The checker proves that anchors exist and point at the named symbols. It cannot tell whether the claim about them is true, whether the path is the one that runs in production, or whether a step is missing. Those are the reader's job; the anchors make that job quick.
