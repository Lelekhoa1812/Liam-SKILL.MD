# Triage sheet

One row per human report. Each column maps one-to-one to a field of the canonical finding record (see `../../references/reporting-and-evidence.md` and `../finding.schema.json`). This is practitioner guidance and a recommended default procedure, not a standard.

## Sheet template

Copy this table into a spreadsheet or keep it as Markdown. Testers fill the columns marked T. The triage owner fills the rest.

| id | title | area | angle | severity | priority | safety_class | environment | steps | expected | actual | oracle | evidence | dedupe_key | source tester | simulated |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F-001 | short, specific | checkout | exploratory | medium | P2 | active-benign | target, build, client | 1. ... 2. ... | ... | ... | Claims: help text says free shipping over 50 | evidence/F-001/rec.mp4 | checkout\|free shipping not applied\|/cart | human:qa-bash-03 | false |

| Column | Filled by | Maps to finding field | Allowed values and notes |
|---|---|---|---|
| id | triage owner | `id` | `F-001`, `F-002`, ... unique in the run |
| title | T | `title` | Short and specific |
| area | T | `area` | One area name from `plan.md` |
| angle | triage owner | `angle` | One of: functional, property, fuzz, mutation, concurrency, contract, a11y, responsive, i18n, performance, resilience, security, network, exploratory, production-smoke. Most human reports are `exploratory`, `a11y`, `responsive` or `i18n`. |
| severity | triage owner | `severity` | critical, high, medium, low, info. Use the rubric in `../../references/reporting-and-evidence.md`. |
| priority | triage owner | `priority` | P0, P1, P2, P3 |
| safety_class | triage owner | `safety_class` | passive, active-benign (usual for human testing on a test target), disruptive (needs the authorisation record) |
| environment | T (device, browser) and triage owner (target, build) | `environment` | `target`, `build`, `client` (browser, OS, device, assistive technology) |
| steps | T | `steps` | Numbered, exact, runnable from a clean state |
| expected | T | `expected` | What should happen |
| actual | T | `actual` | What happened |
| oracle | T, completed by triage owner | `oracle` | The requirement, claim or FEW HICCUPPS oracle violated. Required for `verified`. |
| evidence | T | `evidence` | Relative paths under `evidence/<id>/`. Required for `verified`. |
| dedupe_key | triage owner | `dedupe_key` | `area\|normalised-symptom\|failing-assertion-or-route` (recommended default) |
| source tester | triage owner | `sources` | `human:<account tag>`, one entry per reporter in the cluster. Use the tag, not a real name. |
| simulated | triage owner | `simulated` | `false` for a real person. `true` for persona or LLM-simulated reports. |

Status, reproductions, human_review, references and notes are not columns. Set `status` to `candidate`, `reproductions` to `{"attempts": 0, "reproduced": 0}`, `human_review` to `null`, `references` to `{"cwe": [], "wstg": [], "cvss_vector": null}` and `notes` to a reviewer note when needed.

## Convert a row into a finding JSON record

1. Copy the row's values into the matching fields. Split `steps` at the numbering into an array of strings.
2. Build `environment` as an object: `target` from the run's target, `build` from the build shown in the report, `client` from the tester's device, OS, browser (and assistive technology, if used).
3. Turn `evidence` into an array of relative paths. Copy the files into `<run-dir>/evidence/<id>/` first. Redact with `scripts/redact.py` if they could hold tokens or personal data.
4. Set `sources` to an array with every reporter in the cluster.
5. Write the record to `<run-dir>/findings/<id>.json`.
6. Validate: `python3 scripts/validate_finding.py <run-dir>/findings --run-dir <run-dir>`. Fix every error. Never invent evidence or an oracle to get past it; leave the record as `candidate`.

Worked example (the row above):

```json
{
  "id": "F-001",
  "title": "Free shipping not applied above the stated threshold",
  "area": "checkout",
  "angle": "exploratory",
  "severity": "medium",
  "priority": "P2",
  "status": "candidate",
  "safety_class": "active-benign",
  "environment": {"target": "<target-url>", "build": "<build>", "client": "Safari on a phone, iOS version as reported"},
  "steps": ["Sign in as a test account", "Add items worth 60 to the cart", "Open the cart"],
  "expected": "Shipping shows as free",
  "actual": "Shipping shows a charge",
  "oracle": "Claims: the help text promises free shipping above the threshold",
  "evidence": ["evidence/F-001/rec.mp4"],
  "reproductions": {"attempts": 0, "reproduced": 0},
  "human_review": null,
  "simulated": false,
  "references": {"cwe": [], "wstg": [], "cvss_vector": null},
  "dedupe_key": "checkout|free shipping not applied|/cart",
  "sources": ["human:qa-bash-03"],
  "notes": ""
}
```

## Cluster-then-verify procedure

1. **Check completeness.** Every row needs title, steps, expected, actual and one piece of evidence. Ask the tester for what is missing. Rows still incomplete after the event stay candidates and are not scored.
2. **Compute the key.** Normalise the symptom: lowercase, no device words, no quoted user data. Fill `dedupe_key`.
3. **Cluster.** Sort by key. Then scan near-misses by eye (same route, different wording; same wording, different route).
4. **Merge only when the failing assertion agrees.** Keep one row as the survivor and list all reporters in `sources`. Keep device and browser variants in `notes`. The key can wrongly merge two different bugs, so when unsure keep them apart.
5. **Rate.** Set severity and priority. The number of reporters never sets severity.
6. **Pick what to verify.** Take all high and critical clusters first, then the most-reported, then a sample of the rest, as time allows.
7. **Reproduce.** The verifier works from the written steps and environment only (fresh context), at least 3 attempts, and records "n of m" in `reproductions`. A second human reproduces anything an agent cannot (devices, assistive technology, taste).
8. **Set the status.**
   - `verified` only when the gate passes: at least 3 attempts, at least 1 reproduced, evidence, oracle, and `human_review` true for security or high or critical severity.
   - `not-reproduced` when attempts fail; ask the reporter for a recording.
   - `rejected` when it is working as intended or out of scope; tell the reporter why.
   - Otherwise stay `candidate`. Candidates go to the report's unverified appendix and never count toward severity or the release recommendation.
9. **Run the tools.** Run `scripts/dedupe.py <run-dir>` to merge records from humans and agents that share a key. Then `scripts/build_report.py <run-dir>`.
10. **Feed back.** Tell each reporter the outcome of their row.
