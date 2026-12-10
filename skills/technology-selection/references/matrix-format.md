# Matrix format for option_matrix.py

Read this when writing or fixing the decision matrix file, or when reading the script's output.

## Contents

- [JSON fields](#json-fields)
- [A full example](#a-full-example)
- [CSV form](#csv-form)
- [Reading the output](#reading-the-output)
- [How the sensitivity check works](#how-the-sensitivity-check-works)
- [What the script cannot tell you](#what-the-script-cannot-tell-you)

## JSON fields

| Field | Required | Meaning |
| --- | --- | --- |
| `decision` | no | One line naming the choice. Printed at the top of the report. |
| `as_of` | no | The date the matrix was assembled, `YYYY-MM-DD`. Evidence age is counted from here. `--as-of` overrides it; without either, today is used. |
| `scale` | no | `{"min": 0, "max": 5}` by default. Write down what the bottom and top of the scale mean for each criterion in the decision write-up. |
| `criteria[].id` | yes | Short unique key, used in `scores`. |
| `criteria[].name` | no | Human wording. State the need ("jobs survive a node restart"), never a product. |
| `criteria[].weight` | for scored criteria | All scored weights together sum to 1 or to 100. |
| `criteria[].must_have` | no | `true` makes the criterion a pass/fail gate. Give it no weight. |
| `criteria[].max_age_days` | no | Tighter freshness limit for fast-moving facts such as prices or quotas. |
| `options[].id` | yes | Short unique key. |
| `options[].name` | no | Human wording. |
| `options[].baseline` | no | `true` on the option that keeps what exists (or builds in-house when nothing exists). |
| `options[].scores.<criterion>` | yes, per criterion | An object: `score` (scored criteria) or `pass` (must-haves: `true`, `false` or `"unknown"`), plus `evidence`, `date` and optionally `source`. |

`evidence` says what was observed, in a sentence a reviewer can check. `date` is the day you read it, not the day the page was published. `source` is the page, file or spike folder it came from.

## A full example

A team choosing how to run background jobs for an order service. The checker exits 0 on this file.

```json
{
  "decision": "How the order service runs background jobs",
  "as_of": "2026-12-01",
  "scale": {"min": 0, "max": 5},
  "criteria": [
    {"id": "residency", "name": "Job payloads stay in the EU region", "must_have": true},
    {"id": "licence", "name": "Licence allowed by our policy for server use", "must_have": true},
    {"id": "ops", "name": "Operating effort for a three-person team", "weight": 30},
    {"id": "throughput", "name": "Handles 200 jobs a second with retries", "weight": 25},
    {"id": "skills", "name": "Team can run and debug it today", "weight": 20},
    {"id": "cost", "name": "Three-year total cost", "weight": 15, "max_age_days": 60},
    {"id": "exit", "name": "Cost to leave later", "weight": 10}
  ],
  "options": [
    {
      "id": "keep-table",
      "name": "Keep the job table in the existing database",
      "baseline": true,
      "scores": {
        "residency": {"pass": true, "evidence": "database already runs in the EU region (deploy config)", "date": "2026-11-28", "source": "infra/db.tf"},
        "licence": {"pass": true, "evidence": "already in use; no new licence", "date": "2026-11-28"},
        "ops": {"score": 4, "evidence": "no new service; backups and alerts already exist", "date": "2026-11-28"},
        "throughput": {"score": 3, "evidence": "spike: 260 jobs/s sustained with skip-locked polling on staging-sized data", "date": "2026-11-30", "source": "spike/job-table"},
        "skills": {"score": 5, "evidence": "all three engineers have shipped changes to it", "date": "2026-11-28"},
        "cost": {"score": 4, "evidence": "fits current instance; measured CPU +6% in the spike", "date": "2026-11-30"},
        "exit": {"score": 5, "evidence": "plain SQL table; nothing to migrate away from", "date": "2026-11-28"}
      }
    },
    {
      "id": "managed-queue",
      "name": "Cloud provider's managed queue",
      "scores": {
        "residency": {"pass": true, "evidence": "provider docs list the EU region as available for the queue", "date": "2026-11-29", "source": "provider docs, regions page"},
        "licence": {"pass": true, "evidence": "service terms; no code licence involved", "date": "2026-11-29"},
        "ops": {"score": 5, "evidence": "fully managed; no patching", "date": "2026-11-29"},
        "throughput": {"score": 5, "evidence": "documented quota well above 200 msg/s per queue", "date": "2026-11-29", "source": "provider docs, quotas page"},
        "skills": {"score": 3, "evidence": "one engineer has used it; local testing needs an emulator", "date": "2026-11-29"},
        "cost": {"score": 2, "evidence": "pricing page: per-request charge plus cross-zone transfer; estimate in cost sheet", "date": "2026-11-29", "source": "provider pricing page"},
        "exit": {"score": 2, "evidence": "proprietary API; leaving means rewriting producers and consumers", "date": "2026-11-29"}
      }
    },
    {
      "id": "self-hosted-broker",
      "name": "Self-hosted open-source broker",
      "scores": {
        "residency": {"pass": true, "evidence": "we choose the region", "date": "2026-11-29"},
        "licence": {"pass": true, "evidence": "LICENSE file at the release tag is a permissive licence", "date": "2026-11-29", "source": "project repository, LICENSE at tag"},
        "ops": {"score": 2, "evidence": "new cluster to patch, monitor and back up", "date": "2026-11-29"},
        "throughput": {"score": 5, "evidence": "project docs and our spike both exceed 200 msg/s", "date": "2026-11-30"},
        "skills": {"score": 2, "evidence": "nobody on the team has run it in production", "date": "2026-11-29"},
        "cost": {"score": 3, "evidence": "two small instances plus on-call time; estimate in cost sheet", "date": "2026-11-29"},
        "exit": {"score": 4, "evidence": "standard protocol; several compatible brokers exist", "date": "2026-11-29"}
      }
    },
    {
      "id": "hosted-saas-queue",
      "name": "Third-party hosted queue",
      "scores": {
        "residency": {"pass": false, "evidence": "vendor docs list US regions only", "date": "2026-11-29", "source": "vendor docs, regions page"},
        "licence": {"pass": true, "evidence": "service terms reviewed", "date": "2026-11-29"},
        "ops": {"score": 5, "evidence": "fully managed", "date": "2026-11-29"},
        "throughput": {"score": 4, "evidence": "plan limit 500 msg/s on the middle tier", "date": "2026-11-29"},
        "skills": {"score": 3, "evidence": "simple HTTP API", "date": "2026-11-29"},
        "cost": {"score": 3, "evidence": "pricing page middle tier", "date": "2026-11-29"},
        "exit": {"score": 2, "evidence": "proprietary API", "date": "2026-11-29"}
      }
    }
  ]
}
```

The baseline wins here, 4.05 to 3.85, and holds under a 20% swing of every weight. The hosted queue scores well but is vetoed on residency: a score never buys back a failed must-have.

## CSV form

One row per option per criterion, which is how a spreadsheet exports naturally. Required columns: `criterion, weight, must_have, option, score, evidence, date`. Optional: `source, baseline, criterion_name, option_name, max_age_days`. For a must-have row, leave `weight` empty and put `pass`, `fail` or `unknown` in `score`. Mark the baseline with `yes` in `baseline` on any of its rows.

```csv
criterion,weight,must_have,option,score,evidence,date,baseline
residency,,yes,keep-table,pass,database runs in the EU region,2026-11-28,yes
residency,,yes,managed-queue,pass,regions page lists the EU region,2026-11-29,
ops,60,no,keep-table,4,no new service to run,2026-11-28,yes
ops,60,no,managed-queue,5,fully managed,2026-11-29,
exit,40,no,keep-table,5,plain SQL table,2026-11-28,yes
exit,40,no,managed-queue,2,proprietary API,2026-11-29,
```

The CSV form has no `decision`, `as_of` or `scale`; pass `--as-of`, `--scale-min` and `--scale-max` when the defaults do not fit.

## Reading the output

- **Options** lists the ranked totals on the score scale, then vetoed and unscored options.
- **Sensitivity** shows, for each scored weight, whether the winner survives the swing and the smallest weight change that would hand the win to another option.
- **Findings** are `error` (exit 1), `warning` (exit 1 only with `--strict`) or `note` (never fails).

| Code | Severity | What to do |
| --- | --- | --- |
| `weights-sum` | error | Make the scored weights sum to 1 or 100. |
| `must-have-weighted` | error | Remove the weight. A gate with points lets a total argue with a veto. |
| `evidence-missing`, `evidence-placeholder`, `evidence-memory` | error | Read the primary source and write what it says. |
| `date-missing`, `date-invalid`, `date-future` | error | Record the real day you read it. |
| `evidence-stale` | warning | Re-read the source; prices, quotas and support dates move. |
| `missing-cell`, `score-invalid`, `score-out-of-range`, `pass-invalid` | error | Fill or fix the cell. |
| `too-few-options`, `too-many-options` | error, warning | Two to four options, including the baseline. |
| `no-baseline` | warning | Add keep-current (or build in-house) and score it honestly. |
| `criterion-names-option` | warning | Rewrite the criterion as the need behind it. |
| `vetoed`, `one-survivor`, `all-vetoed` | note, warning, error | Say plainly that the gates decided; if none pass, go back to the user. |
| `straw-man`, `single-real-option` | warning, error | Score every option on the evidence, or drop it and say you compared nothing. |
| `winner-unverified-must-have`, `must-have-unknown` | error, warning | Verify the gate before recommending that option. |
| `tie` | warning | The matrix does not decide; run the spike that separates the two. |
| `fragile` | warning | The result rests on one weight; justify that weight in the write-up or gather the evidence that removes the doubt. |
| `non-discriminating` | note | The criterion is the same for every option; it can stay as a record but changes nothing. |

## How the sensitivity check works

Each scored weight is moved up and down by `--swing` percent of itself (default 20), or by `--swing-by` weight units. The other weights are rescaled in proportion so the sum stays the same, which keeps the comparison fair. Because the totals are then linear in the moved weight, the script also solves for the exact weight at which another option draws level and reports the smallest such change. A flip far outside any plausible weight is reassuring; a flip inside the swing means the decision depends on a judgement call that the write-up must defend.

Score sensitivity matters as much as weight sensitivity. If one score is the shakiest number in the matrix, change it by one point in a copy and rerun: if the winner changes, that score is the unknown the spike should retire.

## What the script cannot tell you

It checks that evidence exists, is dated and is not a placeholder. It cannot check that the evidence is true, primary or relevant, that the weights reflect the constraints you wrote first, or that the scores were set before you knew which option you liked. A passing run is a necessary condition, not a recommendation.
