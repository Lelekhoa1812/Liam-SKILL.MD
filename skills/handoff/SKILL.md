---
name: handoff
description: Write a structured handoff.md that transfers work cleanly to a fresh session or another agent without context rot. Use this whenever the user says "handoff", "hand off", "write a handoff", "pass this to a new session", "continue in a fresh chat", "my context is getting long", "summarise where we are for the next agent", or "make a handover doc", even if they don't name the file. Also use it when a session is getting long and the user wants to carry the work forward cleanly.
---

# Session Handoff

Write a concise, actionable `handoff.md` so a fresh agent session can pick up immediately, without re-reading the whole conversation or repeating dead ends.

The point is continuity. A new agent starts with an empty context, so the file must tell it what is true right now, what was tried, and what to do next. Keep it short enough to read in a minute, and point to sources rather than copying them.

## Workflow

1. **Confirm the destination with your agent's structured question tool** (for example `AskUserQuestion` in Claude Code or `AskQuestion` in Cursor). Offer the project root (`handoff.md`) as the default, plus a custom path if the user wants one. If the user already gave a path in their request, use it and skip the question.
2. **Ask about output and commits** in the same call when possible. Ask whether the user also wants the handoff pasted in a copyable code block in chat. Options: "File only" (default) and "File and copyable block". Ask whether to commit the file. Options: "Do not commit" (default) and "Commit the file". Pushing is never offered by default (see the Git section).
   If your agent has no question tool, or the run is non-interactive, use the defaults (project root, file only, no commit) and name those defaults in your reply so the user can change them.
3. **Check for a focus.** If the user named a next objective (for example "handoff, focus on the auth bug"), prioritise what the next session needs for that task and say so at the top of the file.
4. **Gather facts from the working state.** Check git status, recent commits, modified files, and any plans, PRDs or issues already in play. Verify before writing. Do not claim tests passed unless you saw them pass.
5. **Write `handoff.md`** using the template below. If the target file already exists, do not overwrite it silently. Read it first. If it holds an earlier handoff that may still matter, ask whether to replace it, write a dated name such as `handoff-2026-12-09.md`, or add a new section. Never delete it. Reason: an overwrite can erase another session's only record.
6. **Commit only if asked.** If step 2 or the user's request asked for a commit, follow the Git section below. Otherwise leave the file uncommitted and say so.
7. **Report back.** Give the file path, and if asked, paste the same content in a fenced `markdown` block so it can be copied. Keep the chat summary to a few lines.

## Rules

- **Reference, don't duplicate.** Do not paste large code blocks, full logs, or content already saved in PRDs, plans, ADRs, issues or commits. Point to exact file paths, line numbers, commit hashes or URLs instead. Example: "Auth middleware rewrite in `src/auth/session.ts:40-88`, see commit `a1b2c3d`" beats pasting the diff.
- **Preserve uncertainty.** Mark unverified assumptions, open questions and failed attempts explicitly. The next agent should not rediscover a dead end because the handoff hid it. Use "Unverified:" or "Not yet confirmed:" labels where they apply.
- **Redact secrets.** Never write API keys, tokens, passwords, connection strings or other credentials. If one is relevant, name the variable or secret store location (for example `.env` key `STRIPE_TEST_KEY`) without its value.
- **Tailor to focus.** If the user gave a focus, lead with what that task needs. Trim background that the focus does not need.
- **Stay concise.** Aim for under about 150 lines. Bullets over prose. Each bullet should be something the next agent can act on or check.
- **Check before you cite.** Confirm every file path you list exists and every line number you cite points where you say. Facts from earlier in the conversation are not verified until you see them on disk. Label them as such if you could not check.
- **Say when there is no git.** If the folder is not a git repository, write "Not a git repository" in the Git/environment line rather than leaving it out.
- **Skills only when useful.** In section 6, name a skill or tool only if the next agent would actually load it for this task. Otherwise write "None needed". Do not list generic tools the next agent already has.

## Git: commit and push

Use this section for step 6 only. The commit procedure lives in the `git-commit-hygiene` skill, and this section does not repeat it. Follow that skill for staging, the message, and verification.

- **Default is no commit and no push.** Commit only when the user asked. Push only when the user explicitly asked for a push, and only to the branch they named. Never push to `main` by default, and do not switch branches to push. Reason: a push publishes work to shared history, which needs the user's go-ahead.
- **Mention other work.** Leave uncommitted changes from other sessions alone, and list them in the handoff as uncommitted.
- **Stop on problems.** If there is no `origin` remote, or the push is rejected, report the exact error and stop. Never force-push, never amend or rewrite commits already pushed, and never retry a rejected push with different flags.

## Template for `handoff.md`

Use these six sections, in this order. If a section has nothing to say, write "None" rather than dropping it, so the reader knows it was considered.

```markdown
# Handoff: <short task title>

_Written: <date>. Focus for next session: <user focus, or "general continuation">._

**Start here:** <one or two sentences: what is true now and the first action to take.>

## 1. Goal & Scope
- Objective in one or two sentences.
- In scope / out of scope.
- User-specified focus or constraints.

## 2. Current State & Changes Made
- Completed work (bullets, each with a verifiable pointer).
- Modified files: `path/to/file.ext` (what changed, one line each).
- Git/environment: branch, last commit, uncommitted changes, dev server or services running, env setup needed.

## 3. Key Decisions & Rationale
- Decision: what was chosen. Why: the reason. Source: file, doc, issue or conversation evidence.

## 4. Failed Attempts & Gotchas
- Tried X, failed because Y. Do not retry without Z.
- Edge cases and known traps.
- Unverified items and open questions.

## 5. Next Steps
1. Concrete, ordered task with the file or command to start with.
2. ...
Definition of done: <how the next agent knows it is finished>.

## 6. Relevant Files & Skills
- Inspect first: `path/to/entry-point`, `path/to/config`.
- Reference docs: <URL or path>.
- Skills/tools to load: <only if the next agent would use it for this task; otherwise "None needed">.
```

## Example

**User:** "handoff this, I want the next session to focus on the failing checkout tests"

**Result (abridged):**

```markdown
# Handoff: Checkout refactor

_Written: 2026-12-07. Focus for next session: fix failing checkout tests in `tests/checkout/`._

## 1. Goal & Scope
- Finish moving payment validation out of `src/checkout/controller.ts` into `src/checkout/validate.ts`.
- Focus: 3 failing tests in `tests/checkout/validate.test.ts`. Out of scope: UI changes.

## 2. Current State & Changes Made
- Validation functions moved; controller now imports them (`src/checkout/controller.ts:12`).
- Modified: `src/checkout/validate.ts` (new), `src/checkout/controller.ts`.
- Git: branch `refactor/checkout-validate`, 2 uncommitted files, last commit `4f9e1ab`.

## 4. Failed Attempts & Gotchas
- Changing the rounding helper broke currency tests. Reverted. Do not change `roundMinor()` without checking `tests/money/`.
- Unverified: whether the 3 failures predate the refactor. Check on `main` first.

## 5. Next Steps
1. Run `npm test -- tests/checkout/validate.test.ts` to confirm the current failures.
2. Compare the expected error codes in the test with `validate.ts:44-70`.
Definition of done: all `tests/checkout/` pass, no changes outside the checkout folder.
```


## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
