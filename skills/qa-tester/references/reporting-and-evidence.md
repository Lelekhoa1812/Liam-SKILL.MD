Read this when you record findings, capture evidence, redact it, build the report, or decide how to hand results to CI or a ticket system.

# Reporting and evidence

Contents
- [1. The finding record, field by field](#1-the-finding-record-field-by-field)
- [2. Severity and priority (recommended rubric)](#2-severity-and-priority-recommended-rubric)
- [3. Security findings: CVSS v4.0 and CWE](#3-security-findings-cvss-v40-and-cwe)
- [4. Honest reporting rules](#4-honest-reporting-rules)
- [5. Report layout for decision-makers](#5-report-layout-for-decision-makers)
- [6. Evidence capture per angle](#6-evidence-capture-per-angle)
- [7. Redaction](#7-redaction)
- [8. Interchange formats: SARIF, JUnit, GitHub code scanning](#8-interchange-formats-sarif-junit-github-code-scanning)
- [9. Flaky quarantine and ratchets (practice, not standard)](#9-flaky-quarantine-and-ratchets-practice-not-standard)
- [10. Running the scripts in order](#10-running-the-scripts-in-order)

The record shape, the verification gate, the dedupe keys and the release rule in this file are this skill's own recommended defaults. No standard or provider mandates them. Dated facts about tools and services were read on 7 December 2026: re-verify before relying on them.

## 1. The finding record, field by field

One JSON file per finding, `findings/<id>.json` for candidates and `verified/<id>.json` after verification. The machine-readable definition is `assets/finding.schema.json` (JSON Schema draft 2020-12). `scripts/validate_finding.py` enforces it with clearer messages. Field names are fixed so the scripts and charters agree.

| Field | Meaning and rule |
|---|---|
| `id` | Stable id such as `F-001`. Never reuse or renumber: merged records keep every original id. |
| `title` | Short and specific, a symptom, not a proposed fix. One issue per record, because a report that bundles two bugs cannot be deduped or verified. |
| `area` | The product area or component (`checkout`, `search`). Drives the coverage map. |
| `angle` | One of `functional`, `property`, `fuzz`, `mutation`, `concurrency`, `contract`, `a11y`, `responsive`, `i18n`, `performance`, `resilience`, `security`, `network`, `exploratory`, `production-smoke`. |
| `severity` | `critical`, `high`, `medium`, `low`, `info`: impact if it ships (section 2). |
| `priority` | `P0` to `P3`: fix urgency, set separately from severity. |
| `status` | `candidate` (tester), then `verified`, `rejected` or `not-reproduced` (verifier). Only the verifier sets the last three. |
| `safety_class` | `passive`, `active-benign` or `disruptive`: how risky the test that found it was. Shows reviewers what approval was needed. |
| `environment` | `target` (URL or repo ref), `build` (commit or version), `client` (browser, OS or runtime). Without a build, nobody can tell whether a fix landed. |
| `steps` | Numbered, exact, runnable from a clean state with the data used. Steps are the most important part of a report. |
| `expected`, `actual` | What should happen and what did. Facts only. Put guesses in `notes`, labelled as hypothesis. |
| `oracle` | The requirement, claim, contract, standard or HICCUPPS consistency heuristic that was violated. A finding with no named oracle is an opinion, so verification refuses it. |
| `evidence` | Relative paths under `evidence/<id>/` (no absolute paths, no `..`). Redacted before they are listed. |
| `reproductions` | `{attempts, reproduced}`. Reported as "n of m". Verified needs at least 3 attempts and at least 1 success. |
| `human_review` | `true` once a person has checked it. Required for verified findings of angle `security` or severity `high` or `critical`. `null` means not reviewed. |
| `simulated` | `true` for persona or LLM-simulated user findings. These are hypotheses and can never be verified on their own. |
| `references` | `cwe` (list of ids), `wstg` (list of test ids), `cvss_vector` (CVSS v4.0 string or null). |
| `dedupe_key` | `area|normalised-symptom|failing-assertion-or-route`. For web or API findings use `method + route template + parameter + failure class`. The deduper computes a key when it is missing. |
| `sources` | Tester ids that reported it. The deduper unions these so no tester's evidence is lost. |
| `notes` | Free text: observations, hypotheses, suspected cause. Never required for reproduction. |

Extra fields added by later stages are allowed: `merged_from` and `merged_severities` (deduper), `verifier` (verifier notes).

## 2. Severity and priority (recommended rubric)

Define severity by impact and priority by fix urgency, and set them separately. A cosmetic flaw on the home page can be high priority and low severity. Chromium's public security rubric is a good model: severity is defined by what an attacker can achieve, mitigating factors lower it by one or two levels, and priority follows from it. The five-level table below is a recommended rubric written for this skill, not a standard. Adjust it to the product and write the changed version into `plan.md` so the report states it.

| Severity | Criteria (any one is enough) | Typical priority |
|---|---|---|
| critical | Data loss or corruption of real user data; money moved or charged wrongly; authentication or authorisation bypass; remote code execution; the core journey (sign-up, login, pay, save) is impossible for all users with no workaround. | P0: block the release |
| high | Core journey fails for a large group (a browser, locale, plan or role) or has only a painful workaround; exposure of personal data to the wrong user; a security flaw needing some precondition; sustained outage or crash under normal load; WCAG failure that blocks a task for assistive-technology users. | P1: fix before release |
| medium | A secondary feature is broken or wrong, with a workaround; incorrect output that users can notice but not act on wrongly; performance 2 times or worse than the stated budget; a recoverable error with a poor message. | P2: fix soon |
| low | Minor defect with an easy workaround; layout glitch that does not hide content; wrong copy; rare edge case with no data impact. | P3: backlog |
| info | Observation, risk note or improvement with no defect (a missing log line, a deprecated call, a test gap). Never counts toward the recommendation. | P3 or none |

Mitigating factors that may lower severity by one level, with the reason written in `notes`: needs an authenticated admin, needs physical access, affects only a flag that is off in production. State the lowered level and the unmitigated level.

## 3. Security findings: CVSS v4.0 and CWE

- Put the weakness class in `references.cwe` (for example `CWE-79`). CWE ids describe the kind of weakness, not its severity.
- Score with CVSS v4.0 and store the vector in `references.cvss_vector`, for example `CVSS:4.0/AV:N/AC:L/AT:N/PR:L/UI:N/VC:H/VI:N/VA:N/SC:N/SI:N/SA:N`. State the nomenclature (CVSS-B for base only, CVSS-BT, CVSS-BE or CVSS-BTE when threat or environmental metrics are added). The FIRST specification v1.2 is dated 2024-06-18: re-verify the current version before relying on it. The mandatory base metrics are AV, AC, AT, PR, UI, VC, VI, VA, SC, SI and SA; Supplemental metrics do not change the score. Ratings: none 0.0, low 0.1 to 3.9, medium 4.0 to 6.9, high 7.0 to 8.9, critical 9.0 to 10.0.
- Compute the numeric score with the official FIRST calculator rather than by hand. This skill does not ship a calculator, so record the vector and let a person confirm the score.
- CVSS gives a technical score. Map it to this skill's severity by judgement, and keep both. A high CVSS on an internal-only component may be medium severity here.
- Use EPSS only for published CVEs. A new finding in your own code has no EPSS value.
- Security findings need `human_review: true` before they count. A security tool or a model alone is never enough.
- Report to the target owner privately. Do not publish exploit details in a shared tracker.

## 4. Honest reporting rules

These exist because a report that overstates coverage is worse than no report: the reader acts on it.

1. Separate designed, executed and passed. Designed is what the plan listed, executed is what ran, passed is what ran and met the oracle. State all three as numbers in `plan.md` (`designed: 40`, `executed: 36`, `passed: 33`) and `build_report.py` prints them. If you do not have them, the report says no pass rate is claimed.
2. Name the coverage item behind every coverage claim (a requirement, route, risk, user story). "Tested checkout" is not a claim; "tested requirements R-12 to R-19 for checkout" is.
3. List what was not tested and why, under a `## Not tested` heading in `plan.md`: environment, access, time, out of scope, safety class not authorised, tool unavailable. The report fails visibly when it is missing.
4. State environment, build, tool versions and skill version in `plan.md`.
5. Flag any pass that needed a changed test, mock, skip marker or assertion. A pass obtained by editing the oracle is not a pass.
6. Quote sample sizes when quoting rates. "Found 3 of 5 seeded bugs in 3 runs" is honest; "60% recall" is not.
7. Never count unverified candidates, simulated findings or tool output nobody checked toward severity or the recommendation. They go in Appendix A.
8. Avoid vanity metrics used alone: test count, pass rate, coverage percentage, bugs filed per tester, automation percentage. These are the research team's opinion, supported by the general warning that a measure used as a target stops being a good measure.

## 5. Report layout for decision-makers

`scripts/build_report.py` writes `report.md` from `assets/report-template.md`. The order is chosen so a reader who stops after one screen still has the decision.

1. Release recommendation: ship, ship with conditions or do not ship, with the basis and the limits.
2. Executive summary: counts by severity, the 3 to 5 findings that drive the call, unverified count, designed, executed and passed numbers. No jargon.
3. Scope and authorisation: targets, environment, window, rate caps and kill switch read from `auth.md`. Contacts are not copied into the report.
4. Coverage map against risk: each area, its risk from the plan's risk register, verified and unverified counts, highest verified severity. High-risk areas first in the plan, so gaps are visible.
5. Verified findings: a table, then per-finding detail with steps, expected, actual, oracle, evidence paths and reproductions "n of m".
6. Not tested, and why.
7. Residual risk: what remains unknown, who accepts it.
8. Appendix A, unverified candidates: never counted. Appendix B, run metadata.

The recommendation rule is a recommended default: any verified critical or high finding gives do not ship; any verified medium gives ship with conditions; with no blockers, missing "Not tested" or designed-but-unexecuted checks also give ship with conditions; otherwise ship. The text always says it reflects only what was tested and that a person decides. The report layout follows the OWASP Web Security Testing Guide reporting outline (executive summary, risk-rated findings, detail, appendices). ISTQB's completion-report content (exit criteria, deviations, impediments, unmitigated risks) informs the residual-risk section. The recommendation, the not-tested list and the owner line are this skill's additions. Scale the layout down for small internal runs.

## 6. Evidence capture per angle

Rules for every artefact: store it under `evidence/<id>/`, name it so a stranger can tell what it shows, capture it with synthetic or tagged data, redact before listing it in `evidence`, and prefer a deterministic artefact (a command that fails, a test, an HTTP exchange) over a description.

| Angle | Capture |
|---|---|
| functional, property, mutation, contract | The failing command and its full output (`cmd.txt` with the exact command, `out.txt`), the failing test file, the seed or counterexample for property tests, the surviving mutants list. |
| fuzz, concurrency | The minimised crashing input, the sanitiser or race report, the seed, the stack, and the build flags. Hash of the top stack frames feeds the dedupe key. |
| a11y, responsive, i18n | Screenshot at the failing viewport or locale, the DOM snippet or accessibility-tree excerpt, the rule id from the scanner, the browser and version. |
| UI journeys | A Playwright trace recorded with `retain-on-failure` (the `on` mode is heavy and not recommended by its docs), plus a screenshot. A trace holds network requests, headers, bodies and console logs, so treat it as sensitive and redact before sharing. |
| network, security, API | The request and response pair (method, URL with parameters, status, relevant headers, body), a HAR if several steps matter, and a curl one-liner with secrets replaced by placeholders. |
| performance, resilience | The tool's summary file (for example the k6 end-of-test summary JSON), the exact script and ceilings used, the ramp, the error rate and percentile figures, and the abort condition if one fired. Record the aggregate rps and vus. |
| production-smoke | The read-only request, the response status and timing, the tag proving it was synthetic. |

Keep evidence small. A screenshot or an excerpt that shows the failure beats a 200 MB trace nobody opens. Note the tool versions used.

## 7. Redaction

Evidence leaks secrets. HAR files and traces hold cookies, tokens, passwords in form bodies, session ids and personal data. Redact before anything is attached to a report, ticket or chat, and redact before you commit it.

Facts that shape the design (read 7 December 2026, re-verify before relying on them):
- Chrome DevTools from version 130 omits only three header names by default on HAR export: `Cookie`, `Set-Cookie` and `Authorization`. Tokens in query strings, JSON bodies, form fields and other headers (for example an API-key header) still pass through. A default Chrome export is therefore not safe to share.
- Google's HAR Sanitizer repository was archived on 18 April 2026, so treat it as unmaintained. Other sanitisers exist; this skill does not depend on them.
- `gitleaks` with `--redact` masks secrets in gitleaks's own log and report output. It does not rewrite your evidence files. Use gitleaks (or another scanner) as a detector over the final bundle, not as the scrubber.
- Playwright's trace-viewer documentation page that was read had no sensitive-data warning, but traces include headers and bodies. Treat `trace.zip` as sensitive.

What this skill does:
1. Capture with test accounts and synthetic data so there is little to redact.
2. Run `scripts/redact.py` on every text, JSON and HAR artefact. It replaces Authorization and Proxy-Authorization values, Cookie and Set-Cookie values, bearer and basic tokens, JWTs, private-key blocks, common key shapes (AWS access key ids, GitHub, Slack, Google, Stripe, `sk-` tokens), generic `api_key`, `secret`, `password` and `token` assignments, sensitive query parameters and, with `--emails`, email addresses. Replacements read `[REDACTED:<kind>]`. Keep at most the secret type if a reader needs to tell secrets apart; the script keeps no part of the value.
3. Add the scrub list: pass every known secret for the target (test account password, API keys in use) with `--scrub STRING`. Pattern matching cannot recognise a secret that looks like ordinary text; a literal can.
4. Plant a canary: before the capture, put a fake token and a fake cookie value in the request (for example `CANARY-TOKEN-8841`). After redaction run `redact.py ... --check CANARY-TOKEN-8841`. Exit 1 means the canary survived, so the scrub failed for that capture style: fix the rules or the scrub list and do not share the bundle.
5. Run a secret scanner over the whole run folder as a second detector, then read the redacted files yourself. Redaction is best effort and a human must review before sharing.
6. `redact.py` does not handle binary files. Unpack `trace.zip` and redact its text members, and look at screenshots for visible secrets and personal data.
7. Store evidence in access-controlled storage with a retention period.

## 8. Interchange formats: SARIF, JUnit, GitHub code scanning

The primary outputs are the Markdown report and the per-finding JSON. Emit other formats only when asked, or when a CI system needs them.

SARIF 2.1.0 (OASIS standard, errata 01 dated 28 August 2023):
- Use it for findings that have a code location or a rule, such as static-analysis and dependency findings. Dynamic and UI findings fit it poorly; keep those in JSON and Markdown.
- Structure: `version`, `$schema`, `runs[]`; each run has `tool.driver`, `results[]`, optionally `taxonomies`. A result has `ruleId`, `level`, `message.text`, `locations[]`, and `partialFingerprints` for matching results across runs.
- Classify weaknesses with taxonomies and a result's `taxa` link, not with tags: the specification says tags should not be used to classify results against a scheme such as CWE.
- Map this skill's severity to SARIF `level` (`error`, `warning`, `note`) and keep the original severity in `properties`.

JUnit XML:
- There is no official JUnit XML specification. The format came from Ant, tools support different variants, and attachments are a tool convention. State which variant you target.
- Stick to the common subset: `testsuites`, `testsuite`, `testcase`, `failure`, `error`, `skipped`, `system-out`, `properties`. A testcase passes unless it contains `skipped`, `failure` or `error`. Put evidence paths in `properties` and say they are a convention.

GitHub code scanning (limits read 7 December 2026, re-verify before relying on them):
- GitHub accepts a subset of SARIF 2.1.0: `version` must be `2.1.0`; `tool.driver`, `results[]`, `message.text` and `locations[]` are required; empty strings are not supported; only the first location is used.
- Documented limits include 10 MB per gzip-compressed file, 20 runs per file and 25,000 results per run (the top 5,000 are shown by severity). Over-limit uploads are rejected unless the table says only the top N are shown.
- Alert matching across runs uses `partialFingerprints`. The `upload-sarif` action computes them when missing; the REST API does not. Use consistent file paths and `ruleId`.
- A `security-severity` score above 0.0 and up to 10.0 goes in rule `properties` to rank security alerts.
- Merge gating uses a branch ruleset with "Require code scanning results" and two thresholds per tool: alerts (none, errors, errors and warnings, all) and security alerts (none, critical, high or higher, medium or higher, all). Gating needs the tool's results to be uploaded to the repository, which this skill does not do for you.
- Do not upload findings that contain secrets or customer data to a repository you do not control.

## 9. Flaky quarantine and ratchets (practice, not standard)

These are common practice and this skill's synthesis. They are not standards, and the sources for ratchet thresholds were not verified.

- Gate on new results, not totals. A baseline that records known issues lets CI fail only on new ones (gitleaks supports `--baseline-path` for this; GitHub matches alerts by fingerprint).
- Quarantine flaky tests off the blocking gate but keep running them, with an owner and an expiry date. One public description (Gradle's engineering blog, 2022) reruns a failing test once, flags it flaky if it then passes, and quarantines tests that still fail after more reruns, with a separate job that keeps running quarantined tests. Retries and quarantine hide problems rather than fix them, so review the list on a schedule.
- A flaky finding follows the same verified rule as every other finding (at least 3 attempts and at least 1 reproduction). If a failure reproduces only 1 of 3 times, record "1 of 3", flag it as flaky in `notes`, and say so in the report so readers can weigh it. Prefer a deterministic artefact (a failing command, test or HTTP exchange) as evidence.
- A ratchet on coverage or mutation score (never allow it to drop below the current value) is this skill's suggestion. Do not use a single global coverage threshold, and compare at equal test counts, because coverage and mutation score track real fault detection only weakly once suite size is controlled.

## 10. Running the scripts in order

All five scripts are Python 3 standard library only, make no network calls and write only the paths you give them. Each has `--help` and `--self-test`. Exit codes: 0 ok, 1 findings or validation failure, 2 bad input.

Replace `<run-dir>` with the run folder, for example `qa-run/<timestamp>`.

1. Before any load or fault run, check the ceilings with the aggregate numbers for all testers together:
   ```
   python3 scripts/check_ceilings.py --env staging --rps 20 --vus 10 --duration 300 --hosts <staging-host> --allow-host <staging-host>
   python3 scripts/check_ceilings.py --env production --auth <run-dir>/auth.md --rps 10 --vus 5 --duration 300 --hosts <prod-host>
   python3 scripts/check_ceilings.py --env production --smoke --rps 1 --vus 1 --duration 60 --hosts <prod-host>
   ```
2. Redact each captured artefact before it is listed as evidence, and prove the scrub with a planted canary:
   ```
   python3 scripts/redact.py raw/session.har <run-dir>/evidence/F-001/session.har --scrub <known-test-password> --check CANARY-TOKEN-8841
   ```
   To test a file you did not redact yourself, run `redact.py <file> --check-only --check CANARY-TOKEN-8841`.
3. Validate the candidate records, then the verified ones (add `--strict` in CI):
   ```
   python3 scripts/validate_finding.py <run-dir>/findings --run-dir <run-dir>
   python3 scripts/validate_finding.py <run-dir>/verified --run-dir <run-dir> --strict
   ```
4. Merge duplicates. This writes `<run-dir>/triage.json` and never deletes or edits `findings/`:
   ```
   python3 scripts/dedupe.py <run-dir>
   ```
   Merging by key can join two distinct bugs. The triager confirms both sources agree on the failing assertion, and the verifier replays the surviving record rather than the merged summary.
5. After the verifier has written `verified/*.json`, build the report:
   ```
   python3 scripts/build_report.py <run-dir>
   ```
   Read the warnings it prints: a missing `## Not tested` section or missing designed, executed and passed counts weakens the report, and the report says so.
6. Before sharing, read `report.md` and the evidence yourself, and run the canary check on the final bundle.
