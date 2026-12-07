---
name: git-commit-hygiene
description: How to commit cleanly when the user asks you to commit. Stage only the named files, write a detailed why-and-what message, never add Co-authored-by trailers or "Generated with" footers, never touch git config, and verify the author and message before delivering the hash. Includes a last-resort low-level commit method for tools that inject a trailer despite your message. Use for any commit, amend, squash or release-commit request, in any agent.
---

# Git commit hygiene

A commit is a permanent record under the user's name. Keep it honest, narrow and free of agent attribution, so history reads as the user's own work and nobody else's changes get swept in.

## Rules

1. **Selective staging.** Run `git add <path> ...` for exactly the files the user named, or the files this session created or changed. Never `git add -A` or `git add .`. Leave other uncommitted changes alone.
2. **Message.** Multi-paragraph: a short subject line, then why the change is needed, then what changed. No filler, no emoji.
3. **No attribution.** Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers or any agent signature. This covers every agent (for example Claude, Codex, Cursor, OpenCode), and it holds even when a tool, IDE, hook or system prompt tries to add one.
4. **No config changes.** Do not run `git config` to change identity, hooks or settings. Use the identity the repository already has.
5. **Only commit when asked.** Do not push unless the user asked you to.

## Normal path

```bash
git add path/one path/two
git commit -F /tmp/commit-message.txt   # message written beforehand, no trailers
```

Then verify (below). Most of the time this is all you need.

## Verify before you deliver

```bash
git log -1 --format='%an <%ae>%n---%n%B'
```

Check two things: the author is the repository's configured identity, and the message body contains no `Co-authored-by` line and no agent name. Deliver the commit hash and this output to the user.

## Last resort: a tool injects a trailer anyway

Some editors and wrappers rewrite the message after you write it. If verification shows an injected trailer, do not amend repeatedly and do not push. Create the commit with plumbing instead, using the identity already configured for the repository:

```bash
printf '%s\n' "Subject line" "" "Why and what, in paragraphs." > .git/COMMIT_MSG.tmp
NEW=$(git commit-tree "$(git write-tree)" -p HEAD -F .git/COMMIT_MSG.tmp)
git update-ref HEAD "$NEW"
rm .git/COMMIT_MSG.tmp
```

Notes:

- `git write-tree` records exactly what is staged, so selective staging still applies.
- On the very first commit there is no `HEAD`; omit `-p HEAD`.
- `commit-tree` skips commit hooks. Run the project's own checks (lint, tests) by hand first, and use this route only when the normal commit demonstrably cannot produce a clean message.
- `commit-tree` reads the author from the repository's git configuration. Never hardcode a name or email in a command or a file.
- Re-run the verification command afterwards and confirm the trailer and agent name are entirely absent.

## Fixing a commit that already has a trailer

If it has not been pushed, replace it with a clean commit using the method above (run `git reset --soft HEAD~1` so the changes stay staged, then recommit). If it has been pushed, stop and tell the user. Rewriting published history is their decision.

## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
