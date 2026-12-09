# Confirming a finding, and what a fix must prove

Read this before you call any path a finding, and again when a fix comes back for checking. Section 1 is the gate a path passes before it becomes a confirmed finding. Section 2 says who may close a finding. Section 3 lists the tests a fix needs.

## 1. The confirmation gate

A traced path is a *candidate* until it passes all seven questions below. Answer each with a line reference or a short reason. A clear "no" makes the candidate "not a finding, with a reason" ([method.md](method.md), section 6). A question you cannot answer from the code keeps it a candidate: report it under "Not traced (open)" with the missing fact, never as a finding. Do not settle a doubt by attacking a system; trace it.

1. **Is the source reachable?** Name the actor and the entry point they use (route, message, file, tool call), and show that this actor can reach it in the deployed configuration you can see. A handler that no route mounts is not reachable.
2. **Is the sink reachable from that source?** Every step of the path is in code you read, with `file:line`. A branch that only runs under a flag that is off in every configuration you can see stops the path.
3. **Is there no effective control in between?** Read the whole path, not the first guard. A check earlier in the chain (a schema that rejects the value, middleware that scopes the query) or later (a database constraint, an output encoder) can close it. A control that exists but does not fit this sink, such as HTML escaping before a SQL call, does not count.
4. **Does the attacker control the data that reaches the sink?** Show which part of the value they choose. A value the server generates, or one only an administrator can set, changes the answer.
5. **Is the precondition realistic?** The attack must not need more than the actor already has: no stolen secret, no physical access, no role above theirs. Using a role they do have to gain a higher one is still a finding.
6. **Is the impact demonstrated or traced?** Name the asset and what happens to it: read, changed, deleted, code run, money moved. "Could be dangerous" is not an impact. Show it by the trace, not by an exploit.
7. **Does the severity still match the evidence?** Re-grade against what you proved, not what the class usually allows. A path that leaks one field is not "full account takeover" because the class sometimes is. If the trace proves less than you first thought, lower the grade and say why.

Write the seven answers in the finding, one line each, under the control check. A reader can then disagree with one specific answer instead of the whole finding.

## 2. Who closes a finding

Security work runs in four stages: threat model, audit, fix, independent verification ([threat-model.md](threat-model.md), section 5). The rule that matters most is in the last stage: **whoever wrote the fix never marks the finding closed.** The person or agent that fixed it marks it `fixed` and hands it on. A different reviewer re-reads the changed code against the original path and the three tests below, then marks it `closed` or sends it back with the path that still works.

If no second reviewer is available, leave the finding `fixed` and say in the report that verification is outstanding. Do not relabel it closed to make the report look finished.

## 3. Tests a fix must have

When you propose a minimal fix, name these three tests so the owner knows what "done" means. When you verify a fix, check that all three exist and pass, or read the code to confirm each case where tests cannot run.

1. **The reported trigger.** The exact input from the finding is now refused or made harmless. This proves the reported path is closed, and nothing else.
2. **An alternate path to the same effect.** A different route to the same harm: another endpoint that loads the same object, the same value through a header instead of the query, an encoded or relative form of the path, the bulk version of a single-item call, or a request that was already in flight before the fix took effect. Fixes that patch one call site usually fail here.
3. **A legitimate-use control.** A real user doing the allowed thing still succeeds: the owner can still read their own document, a valid upload still lands. A fix that blocks everyone passes the first two tests and breaks the product.

A fix with only the first test is "patched one path", not "fixed". Say so in the verification note.

Worked failure. Finding F3: any logged-in user can change another account's email address with `PATCH /users/<id>`. The fix adds an ownership check to that handler, and the reported trigger now returns 403. The verifier looks for another way to write the same column and finds `POST /users/batch`, an older bulk-edit route that calls the same model method without the check. Email changes still go through there. F3 goes back to `open` with the batch route named. The legitimate control (a user changing their own address) passed, but two tests out of three is not fixed.
