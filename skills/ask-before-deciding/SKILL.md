---
name: ask-before-deciding
description: Route every decision that belongs to the user through the agent's structured question or choice tool instead of asking in chat text. Use whenever you would otherwise ask the user to pick, confirm or choose between real alternatives, such as scope, approach, naming, destructive actions, or which of several found items to include. Batches all open decisions into one call, puts the recommended option first, and stops until the answer returns.
---

# Ask before deciding

When a choice is the user's to make, put it in front of them in a form they can answer with one click. A chat sentence like "which do you prefer?" buries the question in prose, cannot be batched, and invites the agent to guess and carry on.

## Find your tool

Use your agent's structured question tool (for example `AskUserQuestion` in Claude Code or `AskQuestion` in Cursor). If your agent has no such tool, say so in one sentence, then ask one consolidated question in chat with numbered options and wait. Never imitate a picker with a long menu and then continue without an answer.

## When to ask

Ask when you would otherwise request that the user pick, confirm or choose among real alternatives. Resolve everything else from the request, the code, or one safe default, and proceed without asking. Do not ask about things you can verify yourself.

## How to ask

1. Call the tool in the same turn, before any edit, command or plan text.
2. Batch every open decision into one call, then stop and wait. Continue only from the returned answers.
3. Give each question a short prompt and at least two options. Put the recommended option first and end its label with "(Recommended)".
4. Allow multiple selections only when several options can all apply.
5. Do not add an "Other" option when the tool adds one itself.
6. Make each question stand on its own: the user may see only the dialog, so name the items you are asking about.
7. Read the answers carefully. They may add conditions, ask for a change, or tell you not to proceed. Follow what they actually say.

## One exception: a single low-risk yes or no

A one-line chat echo with a yes or no answer is allowed for one low-risk, reversible item that another skill already routes that way. The main case is saving a clearly low-risk personal preference under [auto-learning](../auto-learning/SKILL.md), which says "Rule: ... Scope: ... Why: ... Save it?" The line must state exactly what will be recorded and must offer no alternatives. Everything else goes through the tool, including any choice between two or more real options, any destructive or shared-file action, and any item that auto-learning marks high-risk or ambiguous. Where the two skills disagree, auto-learning decides which items qualify for the echo.

## Failures to avoid

These are mistakes and must be replaced by the tool call:

- "Reply with 1, 2 or 3" or "Answer A, B or C".
- A bulleted or numbered menu of choices in the message.
- "Confirm and I'll continue" or "Which do you prefer?", except the single low-risk yes or no above.
- Assuming the answer and mentioning it only as an aside.

## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
