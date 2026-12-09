# Clarify

Ask first, if the product does not make it obvious: who reads this text, what do they already know, and how are they likely to feel at this point (rushed, worried, curious)? The same message reads differently to an expert mid-task and to a first-time user who just lost work.

Clear interface text tells people what happened, what it means for them, and what they can do next. Keep the product's terms, facts and voice; change only the words that get in the way.

## Work on the whole path

Read the strings in the order a user meets them: the entry screen, the form, the button, the progress message, the result, the error. A label that looks fine alone can contradict the heading above it or repeat the toast that follows it. Collect the copy for one flow into a single list before editing.

Ask before changing anything with legal, financial or medical meaning, any factual claim, or a term that might be the domain's correct word rather than jargon.

## What to look for

| Problem | How it shows | Fix |
|---|---|---|
| Vague action | "Continue", "Submit", "OK" on a step with a real consequence | verb plus object: "Send invoice", "Delete 3 files" |
| Inside language | team names, code names, database terms in the UI | the user's word for the thing |
| Drifting terms | "project", "workspace" and "space" for one concept | pick one; record it in a short glossary |
| Missing consequence | "Are you sure?" with no detail | say what changes and whether it can be undone |
| Repetition | heading, intro and helper text say the same thing | keep the one that is read first; cut the rest |
| Wrong tone | a joke on a payment failure, alarm on a routine save | match tone to stakes |
| Fragile strings | text built by joining fragments; truncation at narrow widths | whole sentences with placeholders; room to grow |

## Buttons and links

- A button says what happens when pressed, not how to press it. "Download report", not "Click here".
- Use the same verb for the same action everywhere. If the menu says "Archive", the confirmation and the toast say "Archive" too.
- Destructive actions name the object and the effect. Where the action can be reversed safely, offer undo afterwards instead of a confirmation before; people click through confirmations by habit.
- When a confirmation is needed, the confirming button repeats the action ("Delete project"), and the other option is "Cancel" or "Keep project", never a bare Yes or No.
- Link text makes sense read alone, because screen reader users often navigate a list of links.

## Forms

- Every field has a visible label that stays visible while typing. Placeholder text is an example of the format, never the label.
- State format rules, limits and eligibility before the user types, not only in the error.
- Mark required or optional consistently: mark whichever is rarer, and say once what the mark means.
- Error text sits next to the field, says what to change, and does not blame. "Enter a date after today" beats "Invalid date".
- Errors are announced to assistive technology (associated with the field and placed in a live region or moved into focus on submit).

## Errors

Each error message answers, in this order:

1. What did not happen.
2. Why, if the system actually knows and the reason helps.
3. What the user can do now: retry, change something, contact someone, or use another route.

Do not lead with an error code; put it in smaller text for support use. Never guess at a cause the system cannot confirm. For money, privacy, deletion, lost access or blocked work, be plain and calm; warmth is fine, humour is not.

## Waiting, empty and success states

- Loading text names the real operation ("Importing 1,240 contacts"). Show a determinate bar when progress is measurable; never animate fake progress.
- Empty states say which kind of empty this is: first use, no search results, filtered out, no permission, or failed to load. Each needs a different next step.
- Routine success is short or silent. Spell out a success only when it changes what the user should do next ("Invoice sent. The client has 14 days to pay.").

### Outcomes of long-running and agent work

A process ending is not the same as its goal being met. A job, sync, import or AI agent run can exit cleanly and still have done half the work, or none of it. Label the outcome from evidence about the result, not from the fact that the process stopped.

| Outcome | What is true | The interface shows | The interface offers |
|---|---|---|---|
| Completed | the goal was met and the result was checked | what was produced or changed, with a count or link | open the result; undo where possible |
| Partially done | some items or steps succeeded, others did not | how many succeeded and how many did not, and which | retry the failed part only; view the list of failures |
| Failed | nothing useful was produced | what was attempted and the known reason | retry; change inputs; route to help |
| Waiting on someone | the work is paused on an approval, input or decision | who or what it is waiting for, and since when | the action needed, or a way to remind the person |
| Interrupted | stopped by the user, a timeout, a crash or a closed session | where it got to and whether progress was saved | resume from that point; restart; discard |
| Outcome unknown | the system cannot confirm what happened (lost connection, no response) | that the result is unknown, stated plainly | check status again; view logs; contact support |

Rules for this table:

- Never show a success colour, tick or "Done" for anything but Completed.
- "Outcome unknown" is a real state. Showing it as success risks the user acting on work that did not happen; showing it as failure risks a duplicate retry. Say what is known and offer a status check.
- A summary for partial work leads with the shortfall, not the success count.

## Placeholder and sample content

Example copy and seed data look real once shipped, screenshotted or copied into documentation. Do not invent facts in them.

- Example email addresses use a reserved `.example` domain, for instance a mailbox at `team.example` (reserved by RFC 2606 and RFC 6761, so it can never reach a real person).
- No invented street numbers, real-looking postcodes, order numbers, account or tax identifiers, or phone numbers in a real dialling format. Use a visible token such as `<phone>` or a clearly fake pattern of zeros.
- No "Open now", opening hours, prices, ratings, stock levels or delivery times unless the data supplies them. A guessed "Open now" on a closed business is a false promise.
- Names in samples are plainly fictional and varied; avoid real people and real businesses.

## Voice, localisation and accessibility

- Voice stays the same across the product; tone shifts with the moment.
- Write whole messages with named placeholders (`{count} files deleted`) so translators can reorder words. Never concatenate fragments.
- Handle plurals with the platform's plural rules, not `file(s)`.
- Leave room: many languages run 30 per cent or more longer than English in short labels.
- Alt text states what the image tells the reader; decorative images get empty alt text.
- The accessible name of a control includes its visible label, so voice users can say what they see (WCAG 2.5.3).
- Meaning never depends only on colour, an icon or punctuation.

## Checks

- [ ] A newcomer can read each screen in the flow and say what happened and what to do next.
- [ ] Every error and empty state offers a next step.
- [ ] Terms match across buttons, headings, toasts and help text.
- [ ] Long names, large counts, plurals and a longer language do not break the layout, at the target widths and at 200 per cent zoom.
- [ ] Long-running and agent work uses the outcome states above, and nothing is shown as complete without evidence.
- [ ] Sample content contains no invented contact details, identifiers or availability claims.
- [ ] Each message is as short as it can be while keeping its meaning and its way out.

Then run [polish](polish.md) for the final pass.
