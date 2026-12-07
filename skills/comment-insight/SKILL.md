---
name: comment-insight
description: Commenting rules for code generation and modification. Feature additions get a "Motivation vs Logic" block comment; bug fixes get a "Bugs vs Fixes" block comment naming the root cause and the mechanical fix. Use whenever you add a non-trivial feature or fix a bug in any language, so reviewers and future agents can see why the code exists without reading the whole diff. Skip it for small changes.
---

# Comment insight

Code shows what happens. It rarely shows why it was written or what it replaced. A short, technical block comment placed right before the change records the intent while it is fresh, and it survives after the commit message is buried.

## Feature additions

Precede the new code with a block comment titled `Motivation vs Logic`:

- **Motivation:** the objective. What problem or requirement this serves.
- **Logic:** a summary of the implementation approach, in a line or two.

Ignore small changes: renames, formatting, a trivial guard, a one-line tweak.

## Bug fixes

Precede the fix with a block comment titled `Bugs vs Fixes`:

- **Bug:** the root cause, not the symptom.
- **Fix:** the mechanical solution that removes the cause.

## Style

- Use the comment syntax of the target language.
- Keep it concise and technical. Name the mechanism, not the feeling.
- Describe the current code. Do not narrate the history of your edits or mention the ticket conversation.
- Update or delete the comment when the code changes, so it never lies.

## Examples

```python
# Motivation vs Logic
# Motivation: exports timed out on large accounts because rows were loaded all at once.
# Logic: stream rows in fixed-size batches and write each batch before reading the next.
def export_rows(...):
    ...
```

```typescript
/*
 * Bugs vs Fixes
 * Bug: the retry wrapper re-sent a non-idempotent request after a timeout, creating duplicates.
 * Fix: attach a stable idempotency key per logical request and reuse it on every retry.
 */
async function sendWithRetry(...) { ... }
```

## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
