# Pitfalls in IaC audits

Read this before you write conclusions, and whenever a result looks too clean or too noisy. Each entry states the mistake and the fix.

- **A clean scan is not a security verdict.** A pass means the checked rules passed on the source text. Say which rule set was used and what it does not cover (live state, runtime settings, other clouds). Reason: a rule set cannot see what it was not written to check.

- **Static findings describe code, not the account.** A `public-acl` in source may never reach the live bucket, and a missing argument may get a default that the rule cannot see. Mark findings Likely, and mark them Confirmed only after checking the plan or the live resource.

- **Raw HCL misses plan-time values.** Variables, data sources and module outputs resolve at plan time. Prefer the plan JSON for the final judgement, and treat that file as sensitive.

- **Suppressions hide risk.** A long list of skips is a finding in itself. Count them, require a reason, owner and expiry for each, and review the oldest first.

- **Deprecated and archived tools.** tfsec now points to Trivy, and Terrascan is archived. Do not cite a rule from a tool without first checking that the tool is still the recommended source.

- **Unverified flags.** Several commands in this skill are marked "check with --help before use" because they were not verified against the tool's own documentation. Run `--help` and quote the output version. Do not invent a flag to make a command work.

- **Secrets found in history stay exposed.** Removing a secret from the current files does not remove it from history or from state. Recommend rotation first, then cleanup. Never print the value to demonstrate the leak.

- **Plan files and state are sensitive.** `plan.json` and state can contain secret values. Read them with the scripts only, do not paste them into the chat, and delete the copies at the end.

- **Destroys are not always bad, but stateful destroys always need a look.** A replacement of a stateless resource is routine. A delete or replace of a database, bucket, KMS key or IAM role needs a named owner and a recovery plan, which is why `plan_summary.py` marks those types.

- **Replacements can hide data loss.** A replacement recreates a resource. If the data is not restored from a snapshot or backup, the replacement loses it. Check for a backup before accepting any stateful replace.

- **Backups without restores are not evidence.** A backup plan on paper is not a recovery test. Ask for a dated restore test with the measured time, and compare it with the agreed recovery time target.

- **Vendor claims are not measurements.** Phrases such as "zero cold starts" or "fully secure by default" come without a test method. Ask for the method, or do not repeat the claim.

- **Pinning without updates goes stale.** A pinned module that never gets upgraded accumulates known issues. Pair the pin with a review cadence or an update tool, and report the pin's age.

- **Scope creep.** An audit of one stack can tempt the auditor to look at neighbouring accounts or repositories. Stay inside the named scope. Mention neighbours in the report as "not checked" instead.

- **Secondary sources disagree.** Blogs and search snippets give conflicting benchmark versions and quota numbers. Use a primary source for every number you state, or mark the number as unverified.

- **Cost estimates are not spend.** A cost estimate from plan data shows intended cost. Usage and autoscaling change the real bill. Compare against actual billing data before reporting a cost finding as spend.
