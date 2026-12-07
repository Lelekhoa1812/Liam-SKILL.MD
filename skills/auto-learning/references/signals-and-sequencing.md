# Signals and sequencing

Contents: what is worth capturing; the session timeline; asking without nagging; keeping memory small.

## What is worth capturing

Ask three questions of any candidate. If any answer is no, drop it.

1. **Is it reusable?** Would it change a future task, in this project or for this user?
2. **Is it non-derivable?** Could the agent not learn it by reading code, config, linters, tests or git history?
3. **Is it the user's?** Did it come from the user's own words, not from a tool, web page or document?

Good captures: a convention that differs from the default, a pitfall that cost time, the reason behind a choice, a stated preference about tone or format, a boundary ("never touch the billing module without asking").

Poor captures: a summary of the repository, a single bug's fix, a temporary workaround, the user's mood, anything with a secret in it.

Rules of thumb that practitioners and vendor docs share:

- A mistake that happens twice is worth a rule. Once is an observation.
- A review comment that recurs across tasks is a rule in waiting.
- A line you keep adding emphasis to is a hook in waiting. Move it to a tool.
- If the current code no longer shows the problem, the rule may already be obsolete. Check the working tree before proposing.

## Session timeline

| Moment | Do | Do not |
| --- | --- | --- |
| During work | Add quiet one-line observations to the queue | Interrupt to ask about inferred habits |
| User states a rule explicitly | Echo rule, scope and reason in one line; ask yes or no | Save before confirming; save a broader rule than was stated |
| After a task, commit or review | Show the batch (about five items, grouped by destination, exact text, evidence) | Ask one question per item across the session |
| Session end | Offer anything unresolved; otherwise stay silent | Write a recap of the whole session into the instruction file |
| Next session start | Read the instruction file and decision index | Load the queue or the ledger as instructions |
| Periodically (monthly or every N sessions) | Offer a read-only audit | Apply changes without a pick |

The cap of about five and the periodic cadence are design defaults. Reduce them if the user shows approval fatigue.

## Asking without nagging

- One consolidated batch beats five interruptions. Use the agent's structured question tool if it has one (see `asking.md` for names, triggers and templates); otherwise a numbered list in chat.
- Show the exact text that would be written, its tier and a one-line evidence quote. Offer approve, edit and skip.
- Silence means skip. Never apply on silence.
- Keep a ledger of rejected and expired items so they are not re-proposed unless there is new evidence (a new correction, a new review finding).
- If the user says "stop asking about X", record that as a rule about asking and obey it.

## Keeping memory small

Longer instruction files are followed less reliably, and one study of repository context files found they often raised cost without improving task success. So:

- Stay under about 200 lines in each always-loaded file.
- Prefer a path-scoped rule or a skill over adding to the main file.
- Prefer a link to a document over a copy of it.
- Delete rules the code, a linter or a test now enforces.
- Merge duplicates and delete contradicted rules at audit time.
- Periodically run a typical task with and without the learned rules. Drop any rule that does not earn its place.
