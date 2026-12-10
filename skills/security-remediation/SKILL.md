---
name: security-remediation
description: "Resolves existing security findings (threat model, code review, pentest, SAST, DAST or SCA scanner, bug bounty, audit) without starting a new scan. Triages each first (reachable? reproduced by a failing test? true positive, false positive with evidence, accepted risk with owner and expiry, or duplicate), ranks by exploitability and impact rather than scanner label, fixes at the owning boundary, searches for siblings, adds a regression test and a preventive rule, type, wrapper or CI gate, rotates leaked secrets, upgrades or pins vulnerable dependencies with a reason, and hands each fix to an independent verifier. Includes findings_ledger.py, a ledger and SLA checker. Use when the user asks to fix, remediate, triage or close security findings, a scanner report, a pentest or bounty report, a CVE alert or a leaked key. To find new vulnerabilities use security-review instead; for an ordinary non-security bug use bugfix-with-failing-test; to audit pipelines or the supply chain use cicd-supply-chain-audit."
---

# Security remediation

A security finding is closed when the class of defect cannot come back and someone other than the fixer has confirmed it, not when the scanner goes quiet. Most failed remediations patch the one line the report named: the same flaw lives in a sibling handler, the deleted secret still works, or the "fix" breaks legitimate use and gets reverted. This skill turns a list of findings into a ledger where every entry carries its evidence, and `scripts/findings_ledger.py` refuses entries that skip a step.

## When to use

- The user hands over findings to fix: a scanner export (SAST, DAST, SCA, secret scanning, container scan), a penetration test or audit report, a bug bounty submission, a threat-model item the owner accepts as real, or review comments marked security.
- A dependency advisory or CVE alert needs a decision: upgrade, pin, or record that the vulnerable code is not reachable.
- A credential has leaked into code, logs, a ticket or history.
- Someone asks to triage, burn down, prioritise or report on a security backlog, or to set up a gate on overdue findings.

## When not to use

- Looking for new vulnerabilities in code: use [security-review](../security-review/SKILL.md). It is read-only and produces the findings this skill consumes. Do not start a scan to close a ticket; a fresh scan is a new review with its own scope.
- An ordinary defect with no attacker in the story (a crash, a wrong total): use [bugfix-with-failing-test](../bugfix-with-failing-test/SKILL.md).
- Auditing CI workflows, build provenance or the release supply chain: use [cicd-supply-chain-audit](../cicd-supply-chain-audit/SKILL.md). Come back here to fix what it reports.
- A finding that is being exploited right now: run [incident-response](../incident-response/SKILL.md) first. Containment comes before a tidy fix.

## Authority

- Reading findings and code, writing tests, and preparing fixes in a branch need no extra permission.
- Ask the user before each of these, naming the action and its effect: rotating or revoking a credential, rewriting git history, running anything against a shared or production system, accepting a risk on someone's behalf, and publishing an advisory or contacting a reporter. Use your agent's structured question tool (for example `AskUserQuestion` in Claude Code or `AskQuestion` in Cursor); if none exists, ask one consolidated question in chat. Reason: each of these is hard to undo or speaks for the organisation.
- Never start, restart or widen a scan unless the user asks for one. A scan run to "confirm the fix" tests whatever the scanner covers, not the finding.

## Workflow

1. **Load every finding into the ledger** with its original id, source, class (a CWE id where one fits), severity and opened date. Keep ids exactly as the source wrote them; the reporter, the scanner and the verifier all match on them.
2. **Triage each finding before touching code.** Trace the reported path in current source and reproduce it with a failing test or a safe local proof. Then classify it (table below). A scanner label is a lead, not a verdict.
3. **Merge duplicates by root cause.** Mark the extras `duplicate` with `duplicate_of`, so one fix closes them all and nobody counts the same flaw twice.
4. **Rank by exploitability and impact.** Who can reach it, with what access, and what they gain decides the order, not the scanner's label. Method in [references/triage-and-priority.md](references/triage-and-priority.md).
5. **State the invariant and find the owning boundary.** Write one sentence the fix must make true ("a user reads only invoices of their own tenant"), then find the place where trust changes and that rule belongs: the data-access layer, the request schema, the outbound-request wrapper. Fixing the line in the report leaves every other caller open.
6. **Write the regression tests first** and watch them fail: the reported trigger, a second route to the same effect, and a legitimate use that must keep working.
7. **Make the smallest fix at the owner.** One finding or one class per change. Smaller changes are reviewed properly and reverted cleanly.
8. **Fix the class.** Search the codebase for siblings of the pattern, fix or ledger each one. Patterns per class in [references/fix-patterns.md](references/fix-patterns.md).
9. **Add a preventive control** so the class cannot return quietly (next section).
10. **Update the ledger** to `fixed` and run the checker until it exits 0.
11. **Hand back for independent verification.** You mark `fixed`; a different person or a fresh agent context checks the fix against the invariant and the three tests, then marks `verified` or reopens it. How to hand back, and when disclosure applies, in [references/handback-and-disclosure.md](references/handback-and-disclosure.md).

## Triage outcomes

| Classification | Ledger status | What it needs |
| --- | --- | --- |
| Real and reachable | `triaged`, then `fixing` | A failing test or safe proof, the invariant, an owner |
| Not real | `false-positive` | Evidence: the control with file and line, or the reason input cannot reach the sink. "Not exploitable" is a verdict, not evidence |
| Real, not fixing now | `accepted-risk` | An owner with authority to accept it, a reason, and an expiry within a year |
| Same root cause as another | `duplicate` | `duplicate_of` naming an id in the ledger |

Do not classify a finding you could not reproduce or trace as a false positive. Keep it `open` with the missing fact written down; an unexplained dismissal is how real flaws survive audits.

## Preventive controls

A fix without a control holds until the next person writes the same code. Choose the strongest one that fits:

| Strength | Control | Example |
| --- | --- | --- |
| Strongest | Make the unsafe form impossible | A query builder that takes only bound parameters; a type for validated paths |
| Strong | A safe wrapper plus a rule banning the raw call | One outbound HTTP client that blocks internal addresses, a lint rule flagging direct use |
| Good | A static rule or CI gate | A custom rule in the team's static analyser (for example `semgrep` or `CodeQL`, or a `grep` step in CI if neither is available); secret scanning on push |
| Not a control | Code review, training, a comment | These are hopes. Record `no_control_reason` honestly instead |

When no control is practical, say why in `no_control_reason`. An honest gap is more useful to the verifier than a pretend control.

## Leaked secrets

Rotate, then remove. Deleting a key from the code leaves it valid, and git history, forks, caches and CI logs keep the old value. Revoke and replace the credential with its issuer, check its access logs for use since the leak, then remove it from code and load it from the secret store. Rewrite history only with the user's yes, and only as clean-up: rotation is what protects you. Record the rotation in the ledger's `rotation` field; the checker rejects a leaked-secret finding marked fixed without one. Never print the value, a prefix or its hash in tests, logs, commits or the ledger. Details in [references/secrets-and-dependencies.md](references/secrets-and-dependencies.md).

## Vulnerable dependencies

Upgrade to the first fixed version that the project's tests accept. If you cannot (no fix released, a breaking change you cannot absorb yet), pin or override with a comment that names the advisory, the reason and a review date, and add a mitigation at the call site if one exists. If the vulnerable function is not reachable, mark it `false-positive` only with evidence of how you know (no call path, the feature is not compiled in) and keep a reminder to recheck on the next upgrade. Details in [references/secrets-and-dependencies.md](references/secrets-and-dependencies.md).

## Worked example

Finding F-17 (pen test, medium): `GET /invoices/<id>/pdf` returns another tenant's invoice. The scanner backlog also holds F-9, a critical advisory in an image library the service bundles but never calls.

Triage reproduces F-17 with a test: a user from tenant A requests tenant B's invoice id and gets 200. F-9 has no call path to the vulnerable decoder, shown by the import graph, so F-17 is ranked first despite its lower label.

A first patch adds a tenant check to the PDF handler. The invariant is "a user reads only their tenant's invoices", so the sibling search lists every reader of the invoices table and finds `GET /invoices/<id>/csv` and the nightly email job using the same lookup. The fix moves the tenant filter into the repository method every caller uses. Tests: tenant B's PDF is refused, tenant B's CSV is refused, tenant A still downloads their own PDF. Control: the unscoped lookup becomes private and a lint rule bans raw table access outside the repository. The ledger marks F-17 `fixed` with the change, the test path and the rule, and hands it to a reviewer who did not write it. F-9 is upgraded in its own change.

## Check the ledger

```bash
python3 <skill-folder>/scripts/findings_ledger.py <ledger.json> --root <repo>
python3 <skill-folder>/scripts/findings_ledger.py <ledger.json> --gate --sla critical=7,high=30
```

`<skill-folder>` is the folder this SKILL.md is in. Exit 0 means every status has its required fields; 1 lists what is missing (with `--gate`, also any critical or high finding open past its SLA); 2 means the file or an option could not be read. A passing check proves the entries are complete, not that they are true. The format, defaults and a full example are in [references/ledger-format.md](references/ledger-format.md).

## Rules

- **Do not grade your own fix.** The fixer marks `fixed`; only someone else marks `verified`. The person who wrote a fix shares its blind spots.
- **Fix the boundary, not the line.** A check at one call site leaves every other caller of the same sink open.
- **A test that has not failed proves nothing.** Run it against the unfixed code first.
- **Keep proofs safe.** A test needs the smallest input that shows the flaw, aimed at a local or disposable target. Do not write a working exploit or point anything at a shared system.
- **Keep findings private until fixed.** Do not paste details into public issues, commit messages or pull request titles for shipped software before the fix is released; describe the change, not the attack.
- **Keep scope tight.** Refactoring around a security fix hides the fix from reviewers and makes a backport harder.

## References

- [references/triage-and-priority.md](references/triage-and-priority.md): read when classifying a finding, judging a false positive, accepting a risk, or ordering the backlog.
- [references/fix-patterns.md](references/fix-patterns.md): read when choosing where a fix belongs, hunting siblings, or picking a preventive control for a class.
- [references/secrets-and-dependencies.md](references/secrets-and-dependencies.md): read for a leaked credential or a vulnerable dependency.
- [references/handback-and-disclosure.md](references/handback-and-disclosure.md): read when handing a fix to a verifier, when you are the verifier, or when the software is shipped to others and needs an advisory.
- [references/ledger-format.md](references/ledger-format.md): read when writing the ledger or fixing a checker complaint.
- [references/sources.md](references/sources.md): read to see which standard backs a rule.

## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
