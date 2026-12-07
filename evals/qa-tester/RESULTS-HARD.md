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
- It also rejected five verdicts on seeded defects (H02 twice, H08 once, H14 twice). Seeded recall fell in all three buggy runs. The rubric is stricter, not clearly more accurate. I have not reviewed the rejection reasons for those five, so they are unverified as errors or as correct rejections.
- Only four of fifteen runs were rerun. The arm table above still mixes two rubrics, so do not compare arms using the v2 numbers.

## Next experiments

- Review the rejection reasons for the five seeded verdicts that the rubric dropped, and decide whether the rubric's "generally accepted expectation" limb needs a clearer example list before rerunning the other eleven verifications.
- Decide whether to rerun the other eleven verifications under the rubric, so that all arms share one rubric.
- Rerun arm C with a concurrency cap so all three testers really run.
- Add explicit tests for header-based authorisation, CSRF and forwarded-header rate limiting, and check whether the skill's angle references cover them.
