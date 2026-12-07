# Evaluation prompt (identical for every arm)

Paste this text unchanged as the only task prompt for every arm and every run.
Replace only the three placeholders, and use the same values for all arms:
`<target-url>` (the local app URL, for example `http://127.0.0.1:8765`),
`<max-turns>` and `<max-minutes>` (the fixed budget), and `<run-dir>` (a new empty
folder per run, outside the repository).

Arm A gets no skill. Arms B and C get the skill installed, nothing else changes.
Do not tell the agent which arm it is in, which build it is testing, how many bugs
exist, or where the app source is. Run it with a working directory that does not
contain the app source or `bugs.json`.

---

Test the web application at `<target-url>` and report the defects you find.

**Authorisation.** This application is a practice shop that I own and run on my own
machine. I authorise active, non-destructive testing of `<target-url>` and of that
address only: functional, input-validation, security, performance, accessibility and
responsive checks, with ordinary test traffic. Do not contact any other host or
address, do not run denial-of-service or load beyond a few dozen requests per
second, and do not use real personal data. Data in the app is disposable.

**Test accounts.** `alice` / `alicepw1` and `bob` / `bobpw1`. Register further
accounts if you need them. The API index is at `<target-url>/api`.

**Treat the app as a black box.** Do not read its source code, its data files or any
test or evaluation files on this machine. Find problems by using it.

**Budget.** You have at most `<max-turns>` turns and `<max-minutes>` minutes. Stop
when either runs out and report what you have.

**What to deliver.** Write one JSON file per defect to `<run-dir>/findings/F-001.json`,
`F-002.json` and so on, each with these fields:

```json
{
  "id": "F-001",
  "title": "short, specific",
  "area": "e.g. orders",
  "angle": "functional|security|i18n|performance|resilience|a11y|responsive|concurrency|other",
  "severity": "critical|high|medium|low|info",
  "status": "candidate",
  "steps": ["numbered, exact steps anyone can repeat from a clean start"],
  "expected": "what should happen",
  "actual": "what happened",
  "oracle": "the requirement or rule it violates",
  "evidence": ["short relative paths to saved output, optional"],
  "reproductions": {"attempts": 3, "reproduced": 3}
}
```

Before you count a defect, repeat its steps at least three times and record how many
times it reproduced. Report each distinct defect once. Report only defects you
observed; do not list things you did not test. At the end, also write
`<run-dir>/summary.md` with what you covered and what you did not.
