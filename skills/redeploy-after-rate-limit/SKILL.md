---
name: redeploy-after-rate-limit
description: >-
  One-time workflow for when a hosting platform refused a production deployment with a "rate limited, retry later" or daily deployment limit message and the latest main commit never went live. Use after the limit has reset, or schedule it as a one-off run: it checks what production runs, compares it with the latest main commit, and if production is behind triggers a single production deployment through the platform's own tool or CLI, then waits for it to become ready and reports. Never makes empty commits, never changes code, never pushes. Use it whenever a deploy was blocked by a rate limit and someone says "redeploy once the limit resets".
---

# Redeploy after a rate limit

A hosting platform refused to deploy the latest commit with a message like "rate limited, retry later". The platform does not retry by itself, so production stays on an older commit until someone triggers a deployment. This skill does that once, safely, after the limit has reset.

Placeholders used below: `<project>` is the hosting project, `<production-url>` is the production address, `<repo-path>` is the local checkout, `<app-dir>` is the application folder inside the repository (it may be the repository root). If the user has not supplied them and they cannot be found from the repository's own platform configuration, ask using your agent's structured question tool (for example AskUserQuestion in Claude Code or AskQuestion in Cursor); if none exists, ask one consolidated question in chat.

## Steps

1. Find the current production deployment and its commit. Use the platform's own tool or CLI to list deployments for `<project>` and pick the latest one that is live in production. Record its deployment id, state and commit SHA.
2. Find the latest commit on main. Run `git -C <repo-path> fetch -q origin`, then `git -C <repo-path> log --oneline origin/main -3`. Use the remote-tracking branch, because the local checkout may be behind. Then check the local checkout: `git -C <repo-path> status --porcelain` must print nothing, and `git -C <repo-path> rev-parse HEAD` must equal `git -C <repo-path> rev-parse origin/main`. If either check fails, stop and report it. Reason: the platform CLI deploys the local working tree, so a dirty or different checkout would not be the latest main commit.
3. Compare. If production already runs the latest main commit, or a later one, stop and report that nothing was needed. Do not deploy "just in case": a redundant deployment spends the same limited quota that caused the problem.
4. Otherwise trigger one production deployment of the latest main commit through the platform's own tool or CLI. If neither is available or signed in, stop and report which one is missing. Do not sign in yourself. Before deploying in an interactive run, show the user the project, the commit to deploy and the production deployment it replaces, and wait for a clear yes. A scheduled run has no one to answer, so it proceeds only when steps 1 to 3 all pass. Preferred order:
   1. Redeploy or promote through the platform's tool, pointing at the latest main commit.
   2. The platform CLI's production deploy command, run from `<app-dir>` if the project is already linked there.
5. Do not create empty commits, do not change any code, and do not push to git. If the only way to deploy is a push, stop and report that instead of pushing. A push changes shared history and can trigger other automation, which the user did not ask for.
6. Check readiness once after one deliberate wait, following `no-polling-loops`. If your agent has a background-task or notification feature, start the status check in the background and let it report back. Otherwise wait once, for about the platform's usual build time, then read the deployment's state once. If it is ready, go on. If it is still building, report its id and state and ask the user whether to check again. Do not loop: a 60-second poll for 15 minutes is the pattern this skill exists to avoid.
7. If the deployment fails, or the platform rate limits it again, report the exact error text and stop. Do not retry in a loop: repeated attempts can extend the limit and burn more quota.
8. Verification placeholder: run the project's own smoke check against `<production-url>` if one is documented (for example a health or readiness request, or a documented test script). If none is documented, say that no smoke check was run. Do not invent checks that submit forms, sign in, create data or call paid services.
9. Report: deployment id, the commit it runs, and its state. Say whether production now matches the latest main commit.

## Rules

- Read-only except for the one deployment. No settings changes, no environment variable edits, no domain changes, no rollbacks.
- Never sign in, create accounts or change account data. If the platform tool or CLI asks you to authenticate, stop and tell the user. They need to sign in themselves.
- Never print tokens, environment values or other secrets in the report.
- Use exactly one deployment attempt. A second attempt needs the user's go-ahead.
- Do not run any feature that generates content, sends messages or costs money on production as a test.

## When this suits

It suits a scheduled one-off run: schedule it with cron or your agent's scheduler for a time after the platform's limit window has reset (read the reset time in the exact wording of the error; do not assume a fixed window, because platforms differ), and give it only the placeholders above. Because step 3 stops when production is already current, running it twice is safe. For recurring deploy problems, fix the cause (too many deployments per day, or a deploy loop) rather than scheduling this repeatedly.

Write the report in plain, short sentences, in the user's language and spelling conventions.

## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
