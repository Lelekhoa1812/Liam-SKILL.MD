# Triage and priority

Read this when classifying a finding, judging whether a false positive is proven, accepting a risk, or deciding what to fix first.

## Reproduce before you classify

Triage answers one question: can the attacker the report describes cause the harm it describes, in the code as it is today? Work through it in this order, and stop at the first answer that settles it.

1. **Is the code still there?** Check the reported file and line against the current revision. Code moves; a finding against an old commit may now sit in a renamed file, or may be gone. If it is gone, find the change that removed it and cite it.
2. **Can the attacker reach the entry point?** Name the actor (anonymous visitor, signed-in user, another tenant, an admin, a compromised dependency) and the route, message, file or tool call they use. A handler that nothing mounts is not reachable; a route behind an internal-only network is reachable by anyone who is already inside.
3. **Does their input reach the dangerous operation unchanged?** Follow the value through each step. Look for a control that genuinely fits this sink: parameter binding for SQL, context-aware encoding for HTML, an allowlist for redirects. A control meant for another sink (HTML escaping before a shell call) does not count.
4. **Reproduce it.** Write a test that drives the real entry point with the smallest input that shows the flaw, and watch it fail. If a test cannot reach it (a race, a configuration issue), write a safe local proof: a script against a local or disposable instance, kept out of the repository if it could be pointed elsewhere.

If you cannot finish these steps, keep the finding `open` and write the missing fact in its notes ("could not tell whether the gateway strips this header"). Ask the owner of that fact. A finding you could not reproduce is not yet a false positive.

## What counts as false-positive evidence

Evidence lets a stranger check your verdict in a few minutes without repeating your work. Good evidence is one of:

- The control that stops it, with file and line: "`db/query.py:40` binds `region` as a parameter; the scanner matched the f-string in the log call on line 38."
- Proof the input is not attacker-controlled: "the value comes from `settings.REGION`, set only at deploy time."
- Proof the path is not reachable: "the vulnerable `load()` is never imported; the only call is `safe_load()` in `config/read.py:12`, and a lint rule bans `load`."
- A test that shows the hostile input is refused, with its path.

Not evidence: "not exploitable", "scanner noise", "low confidence", "internal only", "test code". These restate the verdict. "Internal only" also needs the network control and who sits inside it. "Test code" needs proof the file is not shipped.

A false positive is about this code, not the pattern. If the scanner was wrong because of a control, that control is now load-bearing: note it, so someone removing it later knows what it protects.

## Accepting a risk

Accepted risk is a decision by someone with the authority to carry the consequence, usually the service or product owner, not the engineer who found it hard to fix. The entry needs:

- **Owner**: a named person or role, not "the team".
- **Reason**: what makes it tolerable now. A compensating control, low exposure, or a planned replacement with its date.
- **Expiry**: a date when the decision is reviewed. Default to 90 days for high and critical, a year at most for anything. An acceptance without an expiry becomes a permanent exception nobody remembers making.

Do not accept a risk on the user's behalf. Prepare the entry and ask who owns the decision.

## Ordering the work

Scanner severity describes the class in general. Priority describes this instance in this system. Rank by these, in order:

1. **Known exploitation.** A flaw listed as exploited in the wild (for example in a known-exploited-vulnerabilities catalogue) and reachable in your code goes first, whatever its score.
2. **Reachability and attacker position.** Reachable by anonymous users beats reachable by signed-in users, which beats reachable only by admins or from inside the network.
3. **Impact on this system's assets.** Data of other users or tenants, money, code execution and credentials outrank availability or information leaks about versions.
4. **Exploit effort.** A one-request exploit outranks a race that needs thousands of attempts.
5. **Blast radius of the fix.** When two items tie, fix the one whose change is smaller first; it lands sooner.

A "critical" dependency advisory with no call path into the vulnerable function usually ranks below a "medium" authorisation flaw any customer can use. Record the reason for the order in the ledger notes so the reviewer and auditor can follow it.

Exploit-probability scores (for example EPSS) and CVSS environmental metrics help when the backlog is large. Use them to sort within a band, not to replace the reachability check.

## Deadlines

The checker's default SLAs, counted from the `opened` date while a finding is `open`, `triaged` or `fixing`:

| Severity | Days |
| --- | --- |
| critical | 7 |
| high | 30 |
| medium | 90 |
| low | 180 |
| info | none |

Use the organisation's own policy when one exists and pass it with `--sla`. The clock stops at `fixed`; the verification queue is reported separately so it does not hide.
