# Ledger format

Read this when writing the findings ledger or fixing a complaint from `scripts/findings_ledger.py`.

The ledger is the single record of every finding from intake to verification. Keep it in the private place the team uses for security work, not in a public issue tracker, while findings are unfixed.

## File shapes

- **JSON**: a list of finding objects, or an object `{"sla_days": {...}, "findings": [...]}`. `sla_days` overrides the default deadlines for this ledger; `--sla` on the command line overrides both.
- **CSV**: one finding per row, with a header row naming the fields below. `id` and `status` columns are required. Empty cells count as missing. Booleans accept `true`, `yes`, `y` or `1`.

## Fields

| Field | Needed for | Meaning |
| --- | --- | --- |
| `id` | all | The source's id, unchanged. Unique in the ledger |
| `source` | all | Where it came from: `sast`, `dast`, `sca`, `secret-scan`, `pentest`, `bounty`, `review`, `threat-model`, `audit` |
| `class` | all | A CWE id in the form `CWE-89` where one fits, otherwise a short class name |
| `severity` | all | `critical`, `high`, `medium`, `low` or `info` (`moderate` is read as `medium`) |
| `status` | all | One of the statuses below |
| `opened` | open, triaged, fixing | Date found, `YYYY-MM-DD`. Starts the SLA clock |
| `title`, `notes` | optional | Short description; triage notes, missing facts, priority reason |
| `fix_ref` | fixed, verified | Commit, pull request or change id |
| `regression_test` | fixed, verified | Path of the test that failed before the fix (a `::name` suffix is allowed) |
| `preventive_control` | fixed, verified (or the next field) | The rule, type, wrapper or CI gate that stops the class |
| `no_control_reason` | when there is no control | Why no control is practical |
| `rotation` | fixed or verified leaked secrets | Where the revoke-and-replace is recorded. Never the value |
| `secret_exposed` | optional | `true` marks a leaked-secret finding whose class is not CWE-798, CWE-259 or CWE-321 |
| `fixer` | verified | Who wrote the fix |
| `verifier` | verified | Who confirmed it; must differ from `fixer` |
| `evidence` | false-positive | The control with file and line, or why input cannot reach the sink |
| `owner` | accepted-risk | Who accepts the risk |
| `reason` | accepted-risk | Why it is tolerable now |
| `expiry` | accepted-risk | Review date, `YYYY-MM-DD`, not passed and within `--max-acceptance-days` (default 365) |
| `duplicate_of` | duplicate | An id in this ledger; chains must not loop |

## Statuses

| Status | Meaning |
| --- | --- |
| `open` | Received, not yet triaged |
| `triaged` | Reproduced or traced, ranked, owner known |
| `fixing` | A change is in progress |
| `fixed` | The change merged with its test and control; awaiting independent verification |
| `verified` | Someone other than the fixer confirmed it |
| `false-positive` | Not a real flaw here, with evidence |
| `accepted-risk` | Real, not fixed now, owned and dated |
| `duplicate` | Same root cause as another finding |

`closed`, `resolved`, `done`, `wontfix` and `ignored` are rejected: each hides which of the above happened.

## Example

```json
{
  "sla_days": {"critical": 7, "high": 30},
  "findings": [
    {
      "id": "PT-2026-04",
      "source": "pentest",
      "class": "CWE-639",
      "severity": "medium",
      "status": "fixed",
      "title": "Cross-tenant invoice download",
      "fix_ref": "change 4812",
      "regression_test": "tests/test_invoices.py::test_other_tenant_pdf_refused",
      "preventive_control": "lint rule banning raw invoice table access outside the repository",
      "fixer": "engineer-a"
    },
    {
      "id": "SCA-311",
      "source": "sca",
      "class": "CWE-502",
      "severity": "critical",
      "status": "false-positive",
      "evidence": "unsafe load() is never imported; the only call is safe_load() in config/read.py:12, and a lint rule bans load()"
    },
    {
      "id": "SECRET-7",
      "source": "secret-scan",
      "class": "CWE-798",
      "severity": "high",
      "status": "verified",
      "fix_ref": "change 4790",
      "regression_test": "tests/test_settings.py::test_key_read_from_environment",
      "preventive_control": "secret scanning on push",
      "rotation": "change ticket 2231: revoked and reissued with the provider",
      "fixer": "engineer-a",
      "verifier": "reviewer-b"
    },
    {
      "id": "DAST-88",
      "source": "dast",
      "class": "CWE-693",
      "severity": "low",
      "status": "accepted-risk",
      "owner": "payments product owner",
      "reason": "legacy admin page retired in the next release; reachable only on the office network",
      "expiry": "2027-03-31"
    },
    {
      "id": "SAST-1450",
      "source": "sast",
      "class": "CWE-89",
      "severity": "high",
      "status": "triaged",
      "opened": "2026-12-01",
      "notes": "reproduced by tests/test_reports.py::test_region_injection; owner is the reports module"
    },
    {
      "id": "SAST-1451",
      "source": "sast",
      "class": "CWE-89",
      "severity": "high",
      "status": "duplicate",
      "duplicate_of": "SAST-1450"
    }
  ]
}
```

Checked on 2026-12-11 this ledger passes; on 2027-01-05 `SAST-1450` is past its 30-day SLA and `--gate` fails.

## Commands

```bash
python3 <skill-folder>/scripts/findings_ledger.py ledger.json --root <repo>
python3 <skill-folder>/scripts/findings_ledger.py ledger.csv --gate --sla critical=3,high=14 --json
python3 <skill-folder>/scripts/findings_ledger.py ledger.json --today 2026-12-11
```

| Exit | Meaning |
| --- | --- |
| 0 | Every finding has the fields its status needs (with `--gate`: and no critical or high finding is past its SLA) |
| 1 | Problems listed; fix the entries, or the findings |
| 2 | The file or an option could not be read |

SLA breaches of any severity are always listed. Only critical and high breaches fail the gate, because those are the ones a release should stop for. The list of `fixed` findings awaiting verification is printed so it cannot grow unnoticed.
