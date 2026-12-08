---
name: code-review-fix-discipline
description: Keeps review and fix loops short and convergent. Maximum three review-fix rounds per batch, later rounds review only new changes and open findings, defects are clustered by root cause and fixed as a class, and resolved findings are never re-reported. Use whenever you review a diff or batch of changes and then fix what you found, run a self-review pass, or are stuck in a loop of patch, re-review, patch again.
---

# Code review and fix discipline

Open-ended review loops waste effort: each pass finds a little more, fixes one symptom at a time, and re-reports things already settled. Bound the loop, group the findings by cause, and fix classes of defect instead of single lines.

**Batch** means the set of changes that one review covers: one diff, one pull request, or the commits for one task. Rounds are counted per batch. A new batch, such as the next task's diff, starts again at round one.

## Rules

1. **Three rounds at most per batch.** A round is one review followed by one fix pass over the batch. If findings remain after round three, stop patching. Reassess the root causes and change the approach instead of adding a fourth patch.
2. **Review the whole batch once.** In round one, read the batch diff and the dependencies it touches. In later rounds, review only the new changes and the findings still open.
3. **Cluster by root cause.** Group defects by type. Fix the entire class, not individual symptoms, then verify every affected instance (search the codebase for siblings of each defect).
4. **Do not re-report.** Never repeat a resolved or already-identified finding unless new evidence shows the fix was insufficient.

## Inside a goal loop

When the review-fix cycle runs inside a [`continuous-refine-loop`](../continuous-refine-loop/SKILL.md) goal, each round here also uses one iteration of that loop, and the loop's own rules apply: its iteration budget (5 by default) and its stall rule (stop when the same failure signature repeats in consecutive iterations). The two limits do not extend each other. Stop at whichever comes first, and report which one stopped the work. A loop's Revalidate stage still has to pass on a fresh run before the goal is called met; a clean review round is not enough on its own.

## Worked loop

1. Review the batch. List findings, each with file, line and root cause.
2. Cluster them. For example, three "missing null check" findings in different handlers are one defect class: unvalidated input at the boundary.
3. Fix the class at the shared point, then search for other instances and check each.
4. Round two: review only what changed in step 3 plus anything still open. Mark each earlier finding resolved or open.
5. Round three: same. If anything is still open, write down why the approach is failing and propose a different one before touching code again.

## Output of each round

Report: findings fixed (by class), findings still open, instances checked, and what changed since the last round. Keep it short; the diff is the evidence.

## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
