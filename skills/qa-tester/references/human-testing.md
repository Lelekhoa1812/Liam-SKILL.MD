# Testing with many real people

Read this when the user wants testing with real people at scale (a bug bash, dogfooding, a beta cohort or a crowd panel), or when agent testing needs human judgement.

## Contents

1. Evidence level
2. When humans beat agents, and when agents beat humans
3. Design the session
4. Prepare
5. Run
6. Triage at scale
7. Convert the triage sheet into finding records
8. Report back to testers
9. Accessibility testing with people who use assistive technology
10. Anti-patterns
11. Generate the kit for a specific product
12. Claims left out

## 1. Evidence level

This file is practitioner guidance. It has a lower evidence level than the rest of the skill. The research found only secondary practitioner write-ups for bug bashes and crowdtesting. It found no official Atlassian, Mozilla, Microsoft, Google or ISTQB guidance, and no data on how tester count relates to bug yield or on how crowd testing is paid or governed.

What the research did verify, and what this file relies on:

- Session-based test management time-boxes exploratory testing with a charter, notes and a debrief (ISTQB CTFL v4.0.1 section 4.4.2 describes session-based testing with a charter). The original Bach paper was not read, so treat the session-sheet layout here as this skill's own template.
- The FEW HICCUPPS consistency oracles (Bolton, DevelopSense, 2012, edited to 2017). See the list in [../assets/human/session-charter.md](../assets/human/session-charter.md).
- WCAG 2.2 (W3C Recommendation, 12 December 2024) as the accessibility target.
- Playwright emulation does not replace real devices; Chrome DevTools device mode is a first-order approximation.
- Simulated users are hypotheses only (NN/g), and an LLM is documented as weak on multi-screen violations and unfamiliar components.

Everything else below (roles, sheet columns, scoring, the triage procedure) is a recommended default from this skill's authors. Do not describe it to the user as an industry standard.

## 2. When humans beat agents, and when agents beat humans

| Use people for | Why |
|---|---|
| Judgement and taste: "this feels wrong", confusing wording, trust | An agent cannot report satisfaction or preference as a human would. Agent task success overstates real success. |
| Real devices, real networks, real browsers | Emulation is first-order only. Low-end phones and iOS Safari issues need the device. |
| Screen readers and other assistive technology | An agent without one must report "needs human". |
| Domain expertise (billing rules, clinical wording, legal copy) | Only a domain expert knows the right answer. |
| Multi-screen flows and custom widgets | Documented blind spots for LLM review. |

| Use agents for | Why |
|---|---|
| Breadth: every route, every form, every viewport | Cheap to repeat. |
| Repetition and regression | Deterministic scripts do not tire. |
| Triage support: clustering, dedupe, reproduction attempts | Mechanical work at volume. |

Combine them. Agents sweep breadth first, so people spend their time on judgement. Agent findings that need human judgement go to people as charters (see [./swarm.md](./swarm.md) for the agent side).

## 3. Design the session

1. **One charter per tester or pair.** A charter names a mission and an area, for example "Explore the checkout with an expired card to find how errors are shown". "Test checkout" does not direct exploration. Use [../assets/human/session-charter.md](../assets/human/session-charter.md).
2. **Timebox.** Practitioner sources suggest sessions of about 60 to 90 minutes, with about two hours as a ceiling, and a split of the charter if it overruns. These are secondary sources. Pick the box and tell testers; stop at the box.
3. **Pair people where it helps.** Pair a domain expert with a fresh pair of eyes, or a tester with an observer who writes notes. Pairing costs people but improves notes and judgement.
4. **Roles.** Facilitator (runs the event and answers questions), triage owner (owns the sheet), verifier (reproduces top items, can be the verifier agent role), safety contact (takes "I saw real personal data" calls), testers.
5. **Sample by persona and device.** Cover the personas and devices in the product's own analytics first. Write the matrix down and assign charters to fill gaps. Personas here are real people with those traits, not simulated ones.
6. **Size the cohort by scope.** Count charters, not heads. Use this rule: number of charters in scope divided by charters one tester can finish in the timebox, plus a margin for no-shows and duplicates. One practitioner guide suggests six to ten participants for a bug bash. Treat that as one data point, not a rule, and do not quote any yield figure. No data links cohort size to bugs found.
7. **Two kinds of cohort.** Internal people (dogfooding, bug bash) are cheap and know the product. Beta users and private crowd panels bring real contexts and real devices but need stronger briefing, consent and intake structure.

## 4. Prepare

Complete every item before inviting anyone. The agent writes the checklist into `<run-dir>/human/prep.md` and shows it to the user.

- **Authorisation record.** Extend the record ([../assets/authorisation-record.md](../assets/authorisation-record.md), rules in [./safety-and-authorisation.md](./safety-and-authorisation.md)) so it names the human testers (or the cohort and who invites them), the environment, the window and the contacts. Reason: people with credentials can cause the same harm an agent can. Laws differ by country; this file gives no legal advice, so ask a lawyer when in doubt.
- **Safe environment.** Use a staging or test environment that matches production closely enough to be useful. Production only if the authorisation record covers it and the user accepts the risk. Real accounts on production invite real emails, real charges and real data exposure.
- **Test accounts and tagged synthetic data.** Create one account per tester (or per pair) with a recognisable tag in the name and email, for example `qa-bash-01`. Seed synthetic records with the same tag. Reason: the tag lets you find and clean up everything afterwards, and separates tester actions from customer data.
- **No real customer data.** Never copy production data into the test environment. If a tester meets what looks like real personal data, they stop and call the safety contact (the briefing says so).
- **Third parties are stubbed.** Payment, email, SMS and webhooks point at sandboxes or stubs. Testers never test a third party's system.
- **Consent and privacy.** Tell testers what is recorded (screens, recordings, device details) and where it is kept. Get consent for recordings. Ask a lawyer about the rules in your jurisdiction; do not paste legal claims into the briefing.
- **Accessibility needs of the testers.** Ask for needs in the invitation (captioned briefing, screen-reader-friendly intake form, a quiet room, extra time). Reason: the intake form itself must be usable, and some testers are there because of how they use the product.
- **Intake.** Choose one single intake form or sheet before the event. Reports in chat, email and screenshots in five places cannot be triaged.
- **Kill switch.** Know how to disable the test environment or pause accounts if something goes wrong, and who can do it.

## 5. Run

1. **Brief.** Hand each tester [../assets/human/tester-briefing.md](../assets/human/tester-briefing.md) and walk through it in five minutes. Check that each tester can log in with their test account before the timebox starts.
2. **Assign charters.** One per tester or pair. Testers may follow interesting leads, but note off-charter time.
3. **Capture evidence as they go.** Ask each tester for: steps (numbered, from a clean state), expected and actual result, a screenshot or screen recording, the device, OS and browser (and version), the build or version shown in the product, the test account used, and the time. A recording is the best evidence for hard-to-describe bugs. Ask testers to blur or crop anything that is not test data.
4. **Search before filing.** Tell testers to look at the intake sheet for a similar report first. Duplicates are fine (the triager merges them) but a "me too" with extra device details is useful.
5. **Facilitate.** Answer "is this a bug?" with "report it, the triager decides". Collect questions and spec gaps in the Questions column.
6. **Debrief.** Five to ten minutes per tester or pair at the end, using the debrief checklist in the charter. This captures what they covered, what blocked them and what they did not cover.
7. **Stop conditions.** The facilitator stops the event if a tester reports real personal data, a safety issue, or damage to a shared system. Stop first, investigate after.

## 6. Triage at scale

Human reports start as `candidate`. They become `verified` only after the verification gate in [./protocol.md](./protocol.md) passes: fresh reproduction at least three times, a named oracle, evidence, and a human gate for security and high-severity items (the human gate is already a human here, but a different person from the reporter should confirm).

Work in this order, using [../assets/human/triage-sheet.md](../assets/human/triage-sheet.md):

1. **Clean the rows.** Fill missing fields by asking the tester. A report with no steps and no evidence stays a candidate and is not scored.
2. **Compute the dedupe key** (recommended default, see the contract): `area|normalised-symptom|failing-assertion-or-route`. Normalise by lowercasing, dropping device words and removing quoted user data. The key is a heuristic; two different bugs can share one. Run [../scripts/dedupe.py](../scripts/dedupe.py) after conversion to merge records that share a key, which preserves every source.
3. **Cluster.** Group rows with the same key, then look at near-misses by eye (same route, different wording). Merge a cluster only when the failing assertion agrees. Keep every reporter as a source, because the extra devices and browsers are evidence.
4. **Rate severity and priority.** Use the severity rubric in [./reporting-and-evidence.md](./reporting-and-evidence.md). Severity is the impact; priority is the order of work. Do not let the number of reporters set severity. Many people hitting a trivial bug is still a low-severity bug.
5. **Reproduce the top items.** Pick the highest-severity clusters first, then the most frequently reported ones. Give the written steps and environment to the verifier role (fresh context, no access to the reporter's notes). See [../assets/charters/verifier.md](../assets/charters/verifier.md). At least three attempts, reported as "n of m". If the verifier cannot reproduce it, mark `not-reproduced` and ask the reporter for a recording.
6. **Human-only findings.** Some items cannot be reproduced by an agent (device-specific, assistive technology, taste). Keep them as `candidate` with a human reviewer named in `notes`, or have a second human reproduce them. Report them in the unverified appendix unless a second human confirmed, and say which.
7. **Security reports.** Route any security-looking item to the human gate and out of the shared sheet if it reveals a live weakness. Do not let a wide cohort see each other's security reports.

## 7. Convert the triage sheet into finding records

Each row maps to one canonical finding JSON record. The mapping, column by column, and a worked example are in [../assets/human/triage-sheet.md](../assets/human/triage-sheet.md). Rules:

- Set `status` to `candidate` for every converted row.
- Set `sources` to the tester ids (use the tag, not a real name). Human testers are not agent ids; use `human:qa-bash-01`.
- Set `simulated` to `false` for a real person. Set it to `true` only for persona or LLM-simulated reports, which can never be verified on their own.
- Copy evidence files into `<run-dir>/evidence/<id>/` and list relative paths. Redact with [../scripts/redact.py](../scripts/redact.py) first when a recording or HAR could hold tokens or personal data.
- Write one file per finding to `<run-dir>/findings/<id>.json`, then run `python3 scripts/validate_finding.py <run-dir>/findings --run-dir <run-dir>`. Fix every error.
- Merge agent findings and human findings in the same `findings/` folder so [../scripts/dedupe.py](../scripts/dedupe.py) sees both. A human report and an agent finding with the same key become one record with two sources.

## 8. Report back to testers

People who hear nothing stop testing. After triage:

- Thank every tester, and say how many reports were merged, verified and rejected, using the counts you actually have.
- Tell each tester the outcome of their own reports (verified, duplicate of, not reproduced, working as intended, needs more information).
- Say what happens next and who to contact. Do not promise fix dates.
- Share the verified findings with the product team through the normal report ([./reporting-and-evidence.md](./reporting-and-evidence.md)). Keep tester names out of the report unless they asked to be credited.
- Delete test accounts and tagged data, and delete recordings on the schedule you told testers.

## 9. Accessibility testing with people who use assistive technology

What the research supports:

- Automated engines cover only part of WCAG, and some checks (keyboard, screen reader, zoom and reflow, reduced motion) need a human or a scripted emulation.
- An agent without a screen reader cannot run a screen-reader test and must write "needs human".
- Free screen readers exist (NVDA is free; VoiceOver and TalkBack are built in), but the notes marked this as background knowledge.

How to use that:

- Recruit people who use assistive technology in daily life and ask what technology and settings they use. Record it in the evidence (technology name and version, browser, OS).
- Give charters on tasks, not on the technology: "Complete a purchase using your usual setup".
- Ask testers to say what blocked them and how. Map the failure to a WCAG 2.2 criterion yourself afterwards, and name it in `oracle`. Do not ask testers to cite criteria.
- Pay or compensate people for their time and skill if they are outside the team. Do not treat them as free test devices.
- Provide the briefing and the intake form in an accessible format, and offer a voice or call-based way to report.

Unverified, check the live source before stating them: how many assistive-technology users are enough for a meaningful finding, which screen reader and browser pairs to prioritise, and any statistics on usage. This skill gives no numbers for them. A formal audit is not replaced by a session of testers; say so in the report.

## 10. Anti-patterns

- Testers using production with real accounts. Use test accounts in a safe environment.
- Unbounded scope ("test everything"). Use charters and a timebox.
- No intake structure. One form, fixed fields.
- Rewarding the raw bug count. It produces many duplicates and trivial reports. Reward verified, high-value findings (see scoring in the bug-bash script).
- Treating human reports as verified. They are candidates until the gate passes.
- Merging by title alone. Merge only when the failing assertion agrees.
- Letting the loudest tester set severity.
- Sharing credentials between testers, or posting them in the chat.
- Testing a third party's system "to see what happens".
- Counting persona or LLM-simulated reports as human results. Label them `simulated`.

## 11. Generate the kit for a specific product

1. Read the run's `map.md` and `plan.md` if they exist (areas, personas, risks, glossary). If not, ask the user for the product name, areas in scope, environment, event window and who is on the safety contact list. Use the agent's structured question tool (for example `AskUserQuestion` in Claude Code or `AskQuestion` in Cursor) for choices; otherwise ask one consolidated question in chat.
2. Copy the four templates from `../assets/human/` into `<run-dir>/human/`. Fill the placeholders: product name, target URL, build, window, roles, charters (one per area, using the charter template and the risks from `plan.md`), contacts.
3. Write one charter per area and persona that agents covered thinly, plus one per area where human judgement matters most. Use the filled examples in the charter template as the model.
4. Create the intake form (or sheet) from the columns of the triage sheet, using fewer fields for testers (title, steps, expected, actual, evidence, device) and leaving the rest for the triager.
5. Produce `<run-dir>/human/prep.md` with the checklist from section 4, each line marked done or open.
6. Show the user the kit and the open items. Do not send invitations or briefings on the user's behalf without their explicit yes. Do not invite anyone from the kit yourself.
7. After the event, follow sections 6 to 8, and add the human findings to the same `findings/` folder.

## 12. Claims left out

These were not verified, so this file does not state them: any crowd size or bug-yield figure, payment or governance models for crowd testing, what Microsoft, Google, Mozilla or Atlassian do for dogfooding, the exact SBTM session-sheet layout and on-charter metrics, the SFDPOT dimensions, and statistics on assistive-technology usage.
