# Decision: How should the internal tool import an uploaded CSV file?

## Frame
- Owner: product owner for the internal tool
- Reversibility: O1 is reversible in a day; O2 needs a job queue and a retry policy; O3 is reversible but holds the request open while the file is parsed
- Criteria: a 2,000-row upload finishes within 10 seconds; a failed import never leaves part of the rows stored
- Mode: parallel (three hats, two rounds)

## Options
- O1: parse the file in the browser and post the rows in batches
- O2: upload the file and parse it on the server in a background job
- O3: post the file to one synchronous endpoint that parses it with the CSV library already in the project

## Open disagreements
- O1: hats disagree. Black and frontline say `issue`: separate batch requests with no shared transaction can leave part of the rows stored, which breaks the second criterion. Green says `needs_evidence`: a staged or single-commit variant might meet the criterion, and whether the batch endpoint commits per request or stages decides it. What would settle it: whether the batch endpoint commits once for all rows or per batch; whether the CSV library can run in the browser; a timed run of the batch path at 2,000 rows.
- O2 and O3: no disagreement between hats. Every hat keeps the same verdict on O2 (`issue`) and on O3 (`needs_evidence`) after round two. Their open points are listed under the recommendation.

## Recommendation
Recommendation by the orchestrator, not a panel verdict.
Recommended option: O3
Why: O2 cannot run on the current production stack, because the frame records no job queue (E2) and the option needs one. O1 has a partial-rows defect that holds unless the batch endpoint commits once for all rows, which the frame does not show. O3 needs no new dependency (E3), and it can meet the no-partial-rows criterion by construction if its parse and insert run in one database transaction. Its 10-second criterion and its timeout exposure are still unmeasured, so the recommendation is conditional.
What would change it: a timed run of 2,000 rows through O3 that exceeds 10 seconds or a client or proxy timeout; or evidence that the batch endpoint commits all rows in one transaction, which would bring O1 back into contention.
Risks it accepts: O3 holds one request open for the full parse. A timeout after the server has committed rows could show the user a failure, and a retry could store the rows twice. Mitigation: one transaction around the insert and a duplicate-upload guard. The change is reversible in a day, so O1 remains available if the timed run fails.

## Human decision
Accepted: pending
Chosen option:
Notes:
