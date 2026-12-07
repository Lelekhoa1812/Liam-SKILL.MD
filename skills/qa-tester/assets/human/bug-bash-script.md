# Bug bash script: <product name>

Fill in every `<placeholder>` before the event. This is practitioner guidance (see `../../references/human-testing.md`). Delete this line once filled.

## 1. Goal

One sentence on what we want to learn. Example: "Find the problems a first-time buyer hits in checkout and onboarding before release `<version>`."

- Product and build: `<product>` `<build or version>`
- Environment: `<target-url>` (test environment, no real customer data)
- Success looks like: `<for example, every charter attempted, top issues reproduced and triaged within 2 days>`

## 2. Scope

In scope: `<areas>`

Out of scope (do not test): `<areas>`, any third-party system (payments, email, SMS, identity providers), any production system, any account that is not yours.

## 3. Schedule

| Time | Activity | Lead |
|---|---|---|
| `<hh:mm>` | Welcome, goal, rules (5 min) | Facilitator |
| `<hh:mm>` | Check logins and devices (10 min) | Facilitator |
| `<hh:mm>` | Session 1, `<timebox>` minutes | Testers |
| `<hh:mm>` | Break (10 to 15 min) | All |
| `<hh:mm>` | Session 2, `<timebox>` minutes (optional) | Testers |
| `<hh:mm>` | Debrief in pairs (5 to 10 min each) | Facilitator |
| `<hh:mm>` | Wrap-up and scores | Facilitator |

Use one session of 60 to 90 minutes if people are new to testing. Do not run past about two hours without a break.

## 4. Roles

| Role | Person | Does |
|---|---|---|
| Facilitator | `<name>` | Runs the event, answers questions, stops it if needed |
| Triage owner | `<name>` | Owns the intake sheet, merges duplicates, asks for details |
| Verifier | `<name or agent verifier role>` | Reproduces top items from the written steps only |
| Safety contact | `<name, contact method>` | Takes calls about real personal data or anything dangerous |
| Environment owner | `<name>` | Can pause accounts or the environment (kill switch) |
| Testers | `<list of tags, for example qa-bash-01 to qa-bash-NN>` | Run charters, report bugs |

## 5. Pairings and test accounts

| Pair | Testers | Device and browser | Account tag | Charter |
|---|---|---|---|---|
| 1 | `<A + B>` | `<for example phone, Safari>` | `qa-bash-01` | `<C-01>` |
| 2 | `<C + D>` | `<for example laptop, screen reader>` | `qa-bash-02` | `<C-02>` |

Pair so that device, persona and experience differ across pairs. One person drives, one observes and notes. Swap halfway.

## 6. Charters

Use `session-charter.md` for each one. List them here.

| Charter | Mission | Area | Timebox |
|---|---|---|---|
| `C-01` | `<Explore ... with ... to discover ...>` | `<area>` | `<minutes>` |
| `C-02` | `<...>` | `<area>` | `<minutes>` |

## 7. When you find a bug

1. Stop and write down exactly what you did, from a clean state.
2. Take a screenshot or screen recording. Crop or blur anything that is not test data.
3. Note the device, OS, browser and version, the build shown in the product, and your account tag.
4. Search the intake sheet for the same problem. If it is there, add your device and any new detail to that row.
5. If it is new, fill the intake form: title, steps, expected, actual, evidence.
6. Say what you expected and why (the spec, the screen next to it, what a user would want). That is the "oracle".
7. Carry on with your charter.

## 8. What not to do

- Do not use real accounts or real customer data. Test accounts only.
- Do not test anything outside the scope above, and never another organisation's system.
- Do not share your login or post it in chat.
- Do not try to break security, flood the system or run scanners. Report suspicious weaknesses to the safety contact privately.
- Do not report a bug you cannot describe. Ask the facilitator for help.
- Do not stay on one bug for the whole session. Report it and move on.
- If you see real personal data or anything dangerous, stop and tell the safety contact straight away.

## 9. Wrap-up

- Each pair does the debrief from `session-charter.md` (5 to 10 minutes).
- The triage owner confirms every report has steps and evidence, or asks the reporter.
- The facilitator states what happens next: triage, reproduction, report back by `<date>`.
- Remove or disable test accounts and delete recordings on `<date>`.

## 10. Scoring

Score verified, high-value findings. Do not score raw count. The triage owner scores after reproduction.

| Result | Points |
|---|---|
| Verified (reproduced by someone other than the reporter) and rated high or critical | 10 |
| Verified, medium | 5 |
| Verified, low | 2 |
| Valuable "needs more information" item that leads to a verified bug | 2 |
| Best evidence (clear steps and recording) | 2 bonus |
| Spec gap or question that changes the product decision | 3 |
| Duplicate of an earlier report | 0 (add device detail to earn 1) |
| Not reproducible, or out of scope | 0 |
| Report with real customer data or breaking a rule in section 8 | minus 5 |

Reasons: reproduction stops guesses from being rewarded, severity stops trivia from winning, and zero points for duplicates and no raw count stops people filing ten copies of one bug. This table is a recommended default; change it, but keep count out of it.
