# Postmortem

Read this after an incident is resolved, when writing or reviewing the postmortem, setting action items, or deciding whether an incident needs one.

## Contents

1. When a postmortem is required
2. Timing
3. Blameless writing
4. Contributing factors
5. Action items
6. Review and sharing
7. Template

## 1. When a postmortem is required

Write one for every incident that meets a trigger defined in advance. The SRE chapter's triggers include user-visible downtime above a threshold, any data loss, on-call intervention such as a rollback, resolution time above a threshold, and a monitoring failure. Any stakeholder may also ask for one. Reason: deciding after the event lets the seriousness of the incident decide whether it gets reviewed.

Set the thresholds in the organisation's policy before the next incident. Where the policy is missing, propose the thresholds and get them agreed; do not invent them in the postmortem.

## 2. Timing

Set the review window in the organisation's own policy. A public vendor guide is one example: the review meeting within 3 calendar days of a severity 1 incident and within 5 business days of a severity 2. the public SRE postmortem chapter does not give a window. Check any figure against the organisation's documents before quoting it.

The timeline is built from the event log while the incident is open. Reason: memory after a week is unreliable, and the timeline is most of the evidence.

## 3. Blameless writing

Describe systems, decisions and information available at the time. Do not name people as causes. Write "the deploy passed the test suite, which did not cover the new path" rather than "the engineer skipped the test".

Why: the public SRE postmortem chapter argues that blame makes people hide problems, and hidden problems grow. Blameless does not mean uncritical. Name the practices and gaps that made the incident worse; just do not blame the person who was operating the system.

Use names only for roles and timeline attribution (who declared, who ran the rollback), not for judgement.

## 4. Contributing factors

Write a list of conditions. Each one must have been true for the impact to happen. Expect several: a change, a missing check, a slow alert, an unclear runbook, a limit nobody knew about.

Do not write a single root cause. Reason: a single cause invites a single fix and hides the other conditions, which stay in place and produce the next incident. Several factors also make the postmortem more honest about how the system actually failed.

For each factor, note how it was found (log, test, timeline entry) so a reviewer can check it.

## 5. Action items

Each action has:

- a short description that addresses a named contributing factor;
- one owner, a named person;
- a due date;
- a status: open, in progress, or done.

Track every action until it is done. Re-check the open items at the next review. Reason: an action item list that nobody checks is the same as no action at all. the public SRE postmortem chapter says an unreviewed postmortem is effectively worthless, and the same applies to unowned actions.

Include detection gaps as actions when an alert or a customer found the problem before monitoring did. Refer the detection review to the `observability-audit` skill when it is available.

Keep actions small enough to finish. Where an action is large, split it and track the first step.

## 6. Review and sharing

Have the draft reviewed by someone who did not run the incident before it is shared more widely. Close every open comment and confirm each action has an owner and date before the review ends.

Share the outcome with the people who need it. Do not include end-user personal data or details that expose customers. Store the final version where the team keeps its postmortems.

## 7. Template

Use the output of `timeline.py --postmortem` as the starting file. It fills the header, the durations, the timeline and the communication gaps from the event log, and leaves placeholders for the parts a person must write.

Sections, in order: Summary, Impact, Durations, Timeline, Communication gaps, Contributing factors, What went well, What went poorly, Detection, Action items. Summary and Impact are written last, once the factors are known, so they describe the incident that actually happened.
