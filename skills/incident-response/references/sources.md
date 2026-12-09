# Sources

Read this to check where a rule in the skill came from, or before changing a figure or role name.

Each entry lists the page and what the skill took from it. Text was re-expressed in the skill's own words; none is copied. Items marked "not in sources" are the skill's own practice and are labelled that way in the rule.

| Source | Supported |
| --- | --- |
| [Google SRE book, Chapter 14: Managing Incidents](https://sre.google/sre-book/managing-incidents/) | Four roles (incident command, operational work, communication, planning); "recursive separation of responsibilities"; operations as the only group changing the system; the stabilise-first principle ("stop the bleeding, restore service, and preserve the evidence"); a clear, live handoff with explicit acknowledgement; periodic updates to responders and stakeholders, usually by email; a live incident document. The chapter gives no fixed update interval. |
| [Google SRE book, Chapter 15: Postmortem Culture](https://sre.google/sre-book/postmortem-culture/) | Postmortem contents (impact, mitigation, root causes, follow-up); blameless review of contributing causes; triggers for a postmortem (downtime above a threshold, data loss, on-call intervention such as a rollback, slow resolution, monitoring failure); criteria defined before an incident; any stakeholder may request one; drafts reviewed before wider sharing; completed postmortems stored in a repository; no end-user information in shared outcomes. The chapter gives no review window. |
| [PagerDuty incident response guide: Incident Commander](https://docs.pagerduty.com/ops-guides/incident-response-guide/incident-commander) | The commander is the decision maker and should not perform remediations or read logs; delegate to named people with a time box; ask for strong objections rather than general agreement; short, factual status updates on a regular cadence; handover is not a failure, with an out-of-band brief and an announcement on the call. |
| [PagerDuty: Severity Levels](https://docs.pagerduty.com/ops-guides/incident-response-guide/severity-levels) | SEV-1 to SEV-5 example scale (lower is more urgent); unsure means the higher level; severity is not debated during the incident and is reviewed afterwards. |
| [PagerDuty: Postmortem Process](https://docs.pagerduty.com/ops-guides/incident-response-guide/postmortem-process) | Example review window: within 3 calendar days for SEV-1 and 5 business days for SEV-2; blame-free description; postmortem owner does not have to resolve follow-up tickets; only P0 and P1 items become tickets. The skill uses the window as an example only. |
| [PagerDuty incident response guide (landing page)](https://docs.pagerduty.com/ops-guides/incident-response-guide) | Role list used as a cross-check: incident commander, deputy, scribe, subject matter expert, customer liaison, internal liaison. |

## Known gaps

- The 30-minute update cadence and the "declare when impact is likely" rule are the skill's own defaults. No fetched source set them.
- The mitigation order in `during-incident.md` section 3 is practical guidance, not quoted from a source.
- The PagerDuty landing page redirects to the docs site; the skill cites the docs site directly.
- Google's chapter 14 page was read through a summary. Re-check exact wording before quoting it in an external document.
