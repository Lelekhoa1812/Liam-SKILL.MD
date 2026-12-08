# Rating scheme and report template

Read this in phase 9, before writing findings or the verdict. It defines how each finding is graded, how each attribute is judged, and the report layout.

## Contents

- Finding severity
- Evidence strength
- Attribute verdicts
- Overall verdict
- Report template
- Rules for the template

## Finding severity

- **Critical**: a stated must-have quality requirement is broken, or a known path leads to data loss, a security compromise or a full outage, with no mitigation. Block the decision until it is addressed.
- **High**: a critical flow lacks a mitigation for a plausible failure, or a significant quality target has no evidence. Fix before release, or record an accepted, owned risk.
- **Medium**: a gap in an enabling practice, such as no load test, a hotspot with a single owner, or a missing ADR for a significant decision. Plan a fix.
- **Low**: an improvement with small consequence, such as naming or minor documentation drift. Optional.
- **Info**: an observation that needs no action.

The levels follow the shape of the risk tiers in AWS's Well-Architected guidance (high and medium risk items, then low risk), adapted to a finding-based review. The reason for a fixed scale: without one, every reviewer rates the same finding differently, and the verdict cannot be compared between reviews.

## Evidence strength

Attach one level to every finding:

- **E1 Executed**: a test, a tool run, a load test or a measured metric, with the command or dashboard cited. The scanner's output counts as E1 for the fact it reports (a cycle, a missing timeout). It does not prove the behaviour at runtime; say so when that matters.
- **E2 Documented**: a named artefact the reviewer read: an ADR, a diagram, a runbook, a configuration file. A diagram proves intent, not behaviour.
- **E3 Asserted**: a claim with no artefact. E3 cannot support a "Met" verdict and cannot be a finding. Put it under "Assumptions and open questions".

## Attribute verdicts

- **Met (evidenced)**: a target is stated, and it is measured or executed (E1), with no open High or Critical finding against it.
- **Met (documented only)**: a target is stated and documented (E2) but not measured. Raise a finding to measure it.
- **Partially evidenced**: some mechanisms exist and gaps remain. Name the gaps.
- **Not evidenced**: no target, or no artefact. Never score this as Met.
- **Contradicted**: evidence shows the design fails the target.

## Overall verdict

- **Approve**: no Critical or High findings, and every priority attribute is at least Met (documented only).
- **Approve with conditions**: no Critical findings; every High finding has a named owner and a date.
- **Do not approve**: any Critical finding, any priority attribute Contradicted, or any priority attribute Not evidenced.

The reason for "Not evidenced" blocking approval: a review that approves what it could not check is rubber-stamping. The reviewer can still say what would change the verdict.

## Failure-mode table

Used in phase 3. One row per remote call, queue consumer or data write on a critical flow.

| Flow | Dependency | Failure | Timeout | Retry and budget | Idempotent? | Degradation | Notes |
|---|---|---|---|---|---|---|---|

## Report template

```markdown
# Architecture review: <system or decision>

Date: <YYYY-MM-DD>   Reviewer: <agent or person>   Scope: <what was and was not reviewed>
Inputs read: <files, ADRs, dashboards, commands run, with paths or URLs>
Not assessed: <items and reasons>

## Verdict
<Approve | Approve with conditions | Do not approve>: <one-sentence reason>

## Priority quality attributes (source: <document>; if none, state "none stated" as a finding)
| Attribute | Target / QAS | Evidence | Verdict |
|---|---|---|---|
| Availability | ... | E1: `<command>` output: ... | Partially evidenced |

## Findings
| ID | Severity | Evidence | Finding | Recommendation | Owner | Due |
|---|---|---|---|---|---|---|
| F-01 | High | E1 `<command>`: ... | ... | ... | ... | ... |

## Failure-mode review (critical flows)
| Flow | Dependency | Failure | Timeout | Retry / budget | Idempotent? | Degradation | Notes |
|---|---|---|---|---|---|---|---|

## Deterministic checks run
| Check | Command | Result | Interpretation |
|---|---|---|---|

## Data and capacity
- Ownership: ...
- Consistency mechanisms: ...
- Load figures and bottleneck: ...

## Security (threats)
| Element / flow | STRIDE | Threat | Mitigation | Residual risk |
|---|---|---|---|---|

## Decisions and documentation
- ADRs reviewed: ...  Missing ADRs for: ...
- C4 consistency: ...

## Assumptions and open questions
- ...

## Trade-offs noted
- ...
```

## Rules for the template

- Every finding has an evidence strength and a file, command or URL. A finding without one moves to "Assumptions and open questions". The reason: the next reviewer must be able to re-check every finding in the list.
- The "Owner" and "Due" columns are filled from the team's own records. Write "unassigned" when no owner exists; do not invent a name or a date.
- The "Deterministic checks run" table lists every scanner check and any tool run, with the exact command. A check that was not run is listed under "Not assessed" with the reason.
- Quote the scanner's output by fact (for example "cycle between two named modules"), not by pasting the full JSON.
- Do not paste secret values, tokens, or personal data into the report. Cite the file and line.

## Example finding row (illustrative, not from a real repo)

| ID | Severity | Evidence | Finding | Recommendation | Owner | Due |
|---|---|---|---|---|---|---|
| F-01 | High | E1 `arch_scan.py` network hit: `orders/clients/inventory.py` line 42, pattern `python-requests`, no timeout hint | Inventory call has no timeout, so a slow inventory service holds request threads for as long as the call takes. | Set a timeout derived from the inventory service's measured latency; add a retry budget and backoff. | unassigned | unassigned |
