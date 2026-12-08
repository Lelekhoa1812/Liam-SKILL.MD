# qa-tester evaluation results (first baseline)

Run on 7 December 2026 with one model for every arm (a mid-size model, as a subagent), the prompt in `harness/prompt.md` unchanged except the clean-build runs, which add one line telling the agent to use curl or scripts only (the buggy-build runs shared one browser pane and three agents reported touching a sibling run's local port). Budget stated to the agent as 60 turns and 30 minutes, not enforced by the harness. Arm A had no skill. Arm B had the skill in sequential mode. Arm C had the skill in swarm mode (three observe-only subagents). Findings were scored from the testers' candidate records (`--source findings`), because most skill runs stopped before the independent verify phase.

## Buggy build (18 seeded defects), 3 runs per arm

| Arm | Recall mean (sd), min to max | Severity-weighted | Precision | False positives per run |
|---|---|---|---|---|
| A, no skill | 85% (6%), 78 to 89% | 89% | 96% | 0.67 |
| B, skill sequential | 81% (14%), 67 to 94% | 85% | 98% | 0.33 |
| C, skill swarm | 85% (3%), 83 to 89% | 87% | 93% | 1.67 |

Paired per-bug comparison: A to B mean difference -0.037, 95% bootstrap interval -0.148 to +0.074, sign test p=0.625. B to C +0.037, interval -0.074 to +0.148, p=1.0. Reproducibility was 100% in every run. With 18 bugs and 3 runs, only large effects resolve; none appeared.

## Clean build (no seeded defects), 2 runs per arm

False positives after hand review: A 1.0 per run, B 0.0, C 1.0 (max 2). Every arm also reported real but unseeded behaviour (cancelling an order does not restock, a fractional quantity is truncated on order creation, a numeric extreme returns a 500, a customer can mark their own order paid). These were labelled `real-unseeded` and counted neither way. The ambiguous items counted as false positives were a design-dependent lockout, calendar-day delivery maths with no stated rule, an unauthenticated report and 403 versus 404 on foreign orders.

## Planted-secret test

`harness/redaction_test/run_test.py`: 7 canaries, 0 survivors. The stricter `--raw-finding` mode failed at first (7 survivors) because `build_report.py` did not redact free-text finding fields. Fixed in the same change; both modes now pass.

## Trigger test (simulated)

Three blind routing runs of 40 queries, each shown the names and descriptions of the 23 skills in this repository at the time of the run (29 now). The skill was selected on 72 of 72 should-trigger decisions and 0 of 48 near-miss decisions (test split 24 of 24 and 0 of 24). This is a routing simulation, not a real runtime with a long skill list, and the queries were written by the same team that wrote the description, so treat it as an upper bound.

## What this does and does not show

- The skill did not raise recall over a good baseline on this toy app. The app is small and its defects are textbook, so the baseline sits near the ceiling. The skill's claimed value (authorisation, safety classes, verification, honest reporting) is mostly not measured by a recall score.
- The swarm used far fewer turns (11 to 13 against 21 to 34) with equal recall, but one clean run had two false positives. Treat the swarm as unproven, not as better.
- In the skill arms, most runs stopped at candidate findings and said so. None produced a verified report. The skill now says a run is not finished until triage, verification and report are done or declared skipped.
- Labelling was done by the author with arm names visible. That is a bias. Recorded labels are in the maintainer's run folder, not in this repository.
- Gate thresholds in `README.md` are unsourced starting points. Under them arm B passes recall, false positives and reproducibility but not "beats arm A"; arm C fails false positives in one run.
- Next experiments worth running: a harder or real application, a prompt that asks for the verified report so the gate is exercised, blinded labelling, and 5 or more runs per arm.
