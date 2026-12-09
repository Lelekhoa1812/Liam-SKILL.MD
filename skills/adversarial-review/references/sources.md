# Sources

Read this when you need to know where a rule in this skill came from, or whether it has been checked.

## Basis

The lens design, the verdict scale, the routing and the loop cap were adapted from a public, MIT-licensed multi-lens code review workflow. Its step files and review prompts were read during research (2026-12-09). The wording here was written from scratch; no prompt text was copied. The project's name and URLs are kept out of this folder because the library is brand-neutral. The research notes that hold the full URLs sit outside this repository.

## What each rule rests on

| Rule in this skill | Where it came from | Status |
| --- | --- | --- |
| Lenses run isolated; blind lens sees the diff only | The workflow's lens configuration and its review step | Verified in read files |
| Spawn all lenses before reading any output | The workflow's review step | Verified in read file |
| Reviewer severity discarded; triage sets the verdict | The workflow's triage step | Verified in read file |
| Verdict scale changed to real, probably-real, probably-false, false | Chosen for this library. The source used a different five-level scale | Local decision, not from the source |
| Loud failure on an unreachable situation is not a defect | The workflow's edge-case prompt and triage step | Verified in read files |
| Drop findings that cannot be grounded | The workflow's triage step | Verified in read file |
| Verification-gap classes: source-text, mock-only, vacuous assertions | The workflow's verification-gap prompt | Verified in read file |
| Route set: intent gap, bad plan, patch, defer; bad plan preferred when unsure | The workflow's triage step | Verified in read file |
| Loop cap of five loopbacks, then escalate | The workflow's triage step and its build review step | Verified in read files |
| Lenses are read-only; the patch route edits by the original implementer | The workflow's routing step | Verified in read file |
| Blind-intent lens prompt file itself | The prompt file did not fetch (not found at its expected path). The lens is described from its listing in the workflow's configuration only | Partly verified; check the lens brief before relying on exact wording |
| Keep build and review in separate sessions where possible | The workflow's developer agent notes | Verified in read file. Not a rule of this skill; the sub-agent and sequential fallbacks in SKILL.md cover the isolation part |

## Not taken from the source

- The source's named agent roles, its severity labels and its file layout.
- Its acceptance-verdict scheme for retrospectives, which is a different process.
- Any claim about how often the source's workflow has been used or how well it performs. None was checked.

## Diff file ledger

The rules in [diff-file-ledger.md](diff-file-ledger.md) are this library's own practice. The git options they rely on are documented here:

| Rule | Source | Status |
| --- | --- | --- |
| `--no-ext-diff` and `--no-textconv` stop a configured external diff driver or text conversion filter from changing the printed patch | https://git-scm.com/docs/git-diff | Official documentation |
| `--literal-pathspecs` makes path arguments literal, so pathspec magic such as `:(exclude)` is not applied | https://git-scm.com/docs/git and https://git-scm.com/docs/gitglossary (pathspec) | Official documentation |
| The per-file ledger, the allowed skip reasons, never opening secret-bearing paths, removed guards as findings, the separate behaviour-changes section, the asymmetric fact check and plan-section restatement | Library practice | No source cited |
