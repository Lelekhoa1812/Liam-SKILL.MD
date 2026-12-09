# Threat-model mode

Read this when the user asks for a threat model, when a review covers a whole service rather than a diff, or when a model from an earlier round already exists and the review should continue from it. The model is a small JSON file that names what is worth protecting, where trust changes, and each threat with an id that never changes. Every later stage (audit, fix, verification) refers back to those ids, so a threat cannot quietly drop out between rounds.

## Contents

- 1. When to write a model
- 2. The file
- 3. Statuses and what closes a threat
- 4. Run the checker
- 5. The four stages and who does each
- 6. Keeping ids stable across versions

## 1. When to write a model

Write one when the scope is a service or a feature with several entry points, when the owner wants a record they can revisit, or when the work will run in stages handled by different people or agents. For a single small diff, the three lists in [method.md](method.md), section 2, are enough; a model adds bookkeeping without adding findings.

Ask before saving the file. The model describes weaknesses, so it belongs where the owner keeps sensitive notes, not in a public issue or a committed folder unless they say so. Offer the location as a question with your agent's structured question tool (for example `AskUserQuestion` in Claude Code or `AskQuestion` in Cursor); if none exists, ask in chat.

## 2. The file

```json
{
  "version": 2,
  "target": "<service or folder>",
  "revision": "<full commit the model was written against>",
  "assets": [
    {"id": "A1", "name": "customer documents", "why": "personal data; contract terms"}
  ],
  "boundaries": [
    {"id": "B1", "name": "browser to API", "from": "any visitor", "to": "API service"}
  ],
  "entry_points": [
    {"id": "E1", "boundary": "B1", "name": "GET /documents", "actor": "logged-in user",
     "evidence": ["routes/documents.py:10-16"]}
  ],
  "threats": [
    {"id": "T1", "title": "user reads another user's document by changing the id",
     "entry_point": "E1", "assets": ["A1"], "status": "finding", "finding": "F1",
     "evidence": ["routes/documents.py:12-15"]},
    {"id": "T2", "title": "document id guessed by enumeration",
     "entry_point": "E1", "assets": ["A1"], "status": "mitigated",
     "justification": "ids are random 128-bit values and the lookup is owner-scoped",
     "evidence": ["models/document.py:8-9"]}
  ]
}
```

- **Ids** carry a fixed prefix: `A` assets, `B` boundaries, `E` entry points, `T` threats, followed by a number. Each id is unique across the whole file.
- **Evidence** is a list of `path:start-end` (or `path:line`) strings, relative to the repository root. Cite the lines that prove the statement, re-read them before saving, and record `revision` so a reader can find the same lines later.
- **Threats** state one attacker goal against one entry point, in plain words. "Injection" is a category, not a threat; "a support agent's search box reaches the raw SQL builder" is a threat.
- **Keep it small.** A model with forty vague threats is read by nobody. Prefer the threats that cross a boundary listed in [method.md](method.md), section 2.

## 3. Statuses and what closes a threat

| Status | Meaning | Needs |
| --- | --- | --- |
| `open` | Not yet investigated | nothing yet |
| `investigating` | Someone is tracing it now | nothing yet |
| `finding` | Traced and confirmed; a finding records it | `finding` id and evidence |
| `mitigated` | A control in the code stops it | `justification` naming the control, and evidence for that control |
| `accepted` | Real, and the owner chose to live with it | `justification` with who accepted it and why, and evidence |
| `retired` | No longer applies (the code is gone or the scope changed) | `justification` and evidence of the change |

A threat moves to `finding` only after it passes the confirmation gate in [confirmation-and-fixes.md](confirmation-and-fixes.md). `accepted` is the owner's decision, never the reviewer's: record who said so. A threat is never deleted; it is retired, so the id stays traceable.

## 4. Run the checker

```text
python3 <skill-folder>/scripts/check_threat_model.py <model.json> --root <repo-root> [--previous <older-model.json>] [--findings <findings.json>] [--json] [--strict]
```

Run `--help` first. It reads the model as data and runs nothing named in it. It reports an error when:

- an id is duplicated or has the wrong prefix;
- an entry point names an unknown boundary, or a threat names an unknown entry point or asset;
- an evidence string is malformed, points outside `--root`, names a missing file, or names lines past the end of the file;
- a closed threat has no evidence, a `finding` threat names no finding, or a `mitigated`, `accepted` or `retired` threat has no justification;
- with `--previous`, an older threat id is missing (a changed title is a warning);
- with `--findings`, a linked finding does not exist, or a finding marked `closed` names no `verified_by`, or names the same party as `fixed_by`.

Exit codes: 0 no errors, 1 errors (or warnings with `--strict`), 2 a file could not be read or parsed. The findings file is a JSON list of ids, or of objects with `id` and optionally `status` (`open`, `fixed`, `closed`, `rejected`), `fixed_by` and `verified_by`.

A pass means the bookkeeping is consistent. It does not mean the cited lines say what the model claims; that is still the reviewer's job.

## 5. The four stages and who does each

1. **Threat model.** List assets, boundaries, entry points and threats; every threat starts `open`.
2. **Audit.** Trace each open threat as in [method.md](method.md), sections 4 to 6. Each threat ends as a finding, `mitigated`, `accepted` (by the owner) or `retired`, with evidence. Threats you could not trace stay `open` with the blocking file named.
3. **Fix.** The owner, or an agent the owner asks, changes the code for each finding and marks the finding `fixed`. This skill does not apply fixes; it states the tests a fix needs ([confirmation-and-fixes.md](confirmation-and-fixes.md), section 3).
4. **Independent verification.** Someone who did not write the fix re-reads the changed code against the original threat, runs or reads the three tests, and either marks the finding `closed` or sets it back to `open` with the path that still gets through.

Whoever fixed a finding never marks it closed. A fixer checking their own work tends to test the path they had in mind, which is the path they already closed. The checker enforces this when `fixed_by` and `verified_by` are filled in.

## 6. Keeping ids stable across versions

When the code changes, update the model rather than writing a new one. Keep every id, add new threats at the next free number, and retire threats that no longer apply. Run the checker with `--previous` on the older file: a missing id is an error, because findings, fix notes and verification records all point at it. If a title had to change, confirm the id still names the same attacker goal; if it does not, retire the old id and add a new one.
