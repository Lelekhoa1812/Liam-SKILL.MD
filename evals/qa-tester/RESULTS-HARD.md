# qa-tester evaluation, harder build (12 seeded defects)

Run on 7 December 2026 against `evals/qa-tester/app-hard/` (12 seeded defects, 5 holdout). Nine runs on the buggy build (three per arm) and six on the clean build (two per arm). Same prompt for every arm, with one added line for all arms: "use curl or scripts only". Arm A had no skill. Arm B ran the skill in sequential mode. Arm C ran the skill in swarm mode, which in practice was partial, because the concurrent-subagent limit refused some tester spawns when all 15 runs started at once.

Verification was applied to every arm: one fresh verifier per run, working from each candidate's written steps only. The verdict is in `verified/` for each run. The scorer reads records with status verified.

## Buggy build, recall of 12 seeded defects

| Arm | Candidate-level recall (per run) | Verified-level recall (per run) |
|---|---|---|
| A, no skill | 50%, 50%, 58% (mean 53%) | 50%, 42%, 58% (mean 50%) |
| B, skill sequential | 58%, 50%, 50% (mean 53%) | 42%, 50%, 50% (mean 47%) |
| C, skill swarm (partial, see above) | 58%, 25%, 58% (mean 47%) | 50%, 25%, 58% (mean 44%) |

No arm is clearly better. Each arm's runs spread over roughly the same range.

## Defects missed in most runs

Missed in all 9 buggy runs: H04 (critical, `X-Role: admin` accepted on the admin route), H07 (rate-limit bypass with a forwarded-for header), H10 (CSRF via text/plain). No run reported any of them, and I checked the wording of every finding title.

Missed in 8 of 9 runs: H01 (coupon stacking beyond the 30% cap). Several runs found a related gift-coupon stacking issue (50% off), which the matcher does not credit to H01. That is a matcher limitation as well as a miss.

Found in most runs: H02 (float money), H05 (stored XSS), H08 (accent-insensitive search), H12 (lossy order ids), H13 (coupon race), H16 (retry storm).

## Clean build (no seeded defects)

Verified records on clean builds are real behaviour the app has without a seeded defect (for example concurrent payments succeeding, usernames differing by case, a lone-surrogate note breaking an order page). They are not false positives in the usual sense, so the README's "at most one verified finding per clean run" threshold does not measure what it should on this app. Verified records per clean run: A 9 and 5, B 5 and 6, C 8 and 1.

## Caveats (read these before using the numbers)

1. **Verifier consistency.** Verifiers applied the "is this a real requirement" test unevenly. One verifier verified all 13 candidates on a run, including items that rest on expectations the app does not state, while other verifiers rejected similar items. The verified-level numbers therefore carry verifier noise.
2. **Shared-scratch contamination.** Several verifiers shared a scratch folder, so scripts overwrote each other and at least one verifier sent requests to another run's app (port 8935, a clean instance). Their findings and verdicts are unaffected in the sense that they were read from each run's findings folder, but their traffic reached other apps. Affected verifications: A-2 all, A-1 all, A-1 none, and possibly C-1 all, which also used the shared folder.
3. **Swarm was partial.** The concurrent-subagent limit refused tester spawns when 15 runs started at once. C-2 all, C-3 all, C-1 none and C-2 none ran some or all testers sequentially. Only C-1 all ran a full three-tester swarm. The swarm-versus-sequential comparison is therefore not reliable from this batch.
4. **Matcher limitations.** Matching is automatic, from routes and keywords. It missed credit for gift-coupon stacking as H01, and it did not hand-label unmatched findings. The clean-build and unmatched numbers are counts, not labelled judgements.
5. **Holdout.** Holdout recall is not reported separately here; the five holdout defects are listed in `app-hard/bugs-hard.json`.

## What this shows

- The harder build roughly halves recall for every arm, so it separates the arms more than the first build did, but not enough to show an advantage.
- Every arm misses the same classes: authorisation logic that depends on a header (H04), CSRF (H10) and forwarded-header rate limiting (H07). Those are the next things to test for in the skill's references, not the scoring.
- The skill arms did not reliably follow their own gate: several stopped at candidates, and verification was run by the harness, not by the skill.

## Rubric reruns (four runs)

The four verifications named in caveat 2 were rerun in isolated folders under a written rubric, fixed before the rerun. A finding is verified only if it reproduces in all three attempts and breaks either a requirement the app states itself or a generally accepted correctness or security expectation with an unambiguous failing outcome. Design choices and undocumented business rules (for example gift-coupon stacking) are rejected. Findings whose only evidence is reading served markup, and high or critical findings, are marked `needs_human`. The rubric text is in the working scratch notes, not in the repository.

| Run | v1 verified (count, recall, seeded matched) | v2 verified under rubric (count, recall, seeded matched) | Seeded verdicts lost |
|---|---|---|---|
| A-1, all | 9, 50%, H02 H05 H08 H12 H13 H14; 2 unmatched | 5, 33%, H05 H08 H12 H13; 0 unmatched | H02, H14 |
| A-2, all | 8, 42%, H05 H08 H12 H13 H14; 2 unmatched | 6, 33%, H05 H08 H12 H13; 1 unmatched | H14 |
| C-1, all | 13, 50%, H01 H02 H05 H08 H12 H13; 5 unmatched | 6, 33%, H01 H05 H12 H13; 1 unmatched | H02, H08 |
| A-1, none (clean) | 9 verified, 9 unmatched | 2 verified, 2 unmatched | not applicable |

What this shows:

- The rubric removed most unmatched findings (A-1 all 2 to 0, A-2 all 2 to 1, C-1 all 5 to 1, A-1 none 9 to 2) and cut the verified count in every run.
- It also rejected five verdicts on seeded defects (H02 twice, H08 once, H14 twice). Seeded recall fell in all three buggy runs. The rubric is stricter, not clearly more accurate. The rejection reasons are reviewed in the all-fifteen section below: the rubric rejects them as undocumented rules or general guidance, while the answer key counts them as seeded defects.
- These four were the first reruns. The next section completes the set, so all fifteen runs now share one rubric.

## Rubric reruns, all fifteen runs

On 8 December 2026 the remaining eleven verifications were rerun under the same written rubric, each in its own folder (`runs/<run>/verified-v2/`), each against its own fresh practice server (ports 8941 to 8951, built to match the run), with one fresh verifier per run. Every candidate has a verdict. The four runs in the previous section are included, so all fifteen now share one rubric.

| Run | Build | v1 verified (count, recall) | Rubric verified (count, recall) | Seeded defects matched under rubric |
|---|---|---|---|---|
| A-1 | all | 9, 50% | 5, 33% | H05 H08 H12 H13 |
| A-2 | all | 8, 42% | 6, 33% | H05 H08 H12 H13 |
| A-3 | all | 11, 58% | 4, 25% | H05 H12 H13 |
| B-1 | all | 7, 42% | 3, 25% | H05 H12 H13 |
| B-2 | all | 13, 50% | 3, 17% | H12 H13 |
| B-3 | all | 10, 50% | 4, 25% | H05 H12 H13 |
| C-1 | all | 13, 50% | 6, 33% | H01 H05 H12 H13 |
| C-2 | all | 9, 25% | 4, 17% | H12 H13 |
| C-3 | all | 10, 58% | 4, 33% | H05 H11 H12 H13 |

Clean builds, verified count under v1 and under the rubric: A-1 9 to 2; A-2 5 to 2; B-1 5 to 5; B-2 6 to 0; C-1 8 to 2; C-2 1 to 1. No clean run gained verified records.

Arm means on the buggy build, three runs each:

| Arm | v1 recall (runs) | Rubric recall (runs) |
|---|---|---|
| A, no skill | 50% (50, 42, 58) | 31% (33, 33, 25) |
| B, skill sequential | 47% (42, 50, 50) | 22% (25, 17, 25) |
| C, skill swarm (partial) | 44% (50, 25, 58) | 28% (33, 17, 33) |

What this shows:

- Every buggy run lost recall under the rubric (nine of nine), and the lower values are 17% to 33%.
- The losses are not random. The rubric rejects four seeded classes, and the verifiers gave substantively the same reason each time: H02 (tax rounding, an undocumented rule) was rejected in all five runs that credited it under v1; H14 (dialog accessibility, general guidance) in all six runs that credited it; H16 (retry and back-off, general resilience guidance) in all five runs that credited it; and H08 (accent-insensitive search, a usability preference) is no longer credited under the rubric in seven of the nine buggy runs. So the drop is mostly a rubric effect against the answer key, not evidence that testers found less.
- Under one rubric, arm means are A 31%, C 28%, B 22%. With three runs per arm and this spread, no arm is clearly better, as before.
- The rubric has not turned clean builds into zero-finding runs. Under the rubric, A-2 clean still verifies a real rule breach (orders accept 1.5 and store 1, against the app's own whole-number rule). So the README's clean-build threshold still does not measure false positives on this app.
- Caveats: the candidates' steps name ports and seeded users that the rubric excludes, so verifiers used fresh names on their assigned port. One C-3 record (F-201) cites a duplicate-id burst as well as the float-id mismatch; its 3 of 3 verdict rests on the float-id mismatch, which reproduced every time. One B-2 verifier made a health check to a port with no server, which failed harmlessly.

## Next experiments

- Decide how the rubric should treat the four seeded classes it rejects (H02 tax rounding, H08 accent-insensitive search, H14 dialog accessibility, H16 retry and back-off). Either amend the rubric and rerun, or keep it and report the answer key's counts as including classes the rubric excludes.
- Rerun arm C with a concurrency cap so all three testers really run.
- Add explicit tests for header-based authorisation, CSRF and forwarded-header rate limiting, and check whether the skill's angle references cover them.
