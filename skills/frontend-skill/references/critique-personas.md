# Walk-through lenses

Supporting reference for [critique](critique.md). A lens is a specific person in a specific situation. Walking the primary task through two or three lenses finds problems a neutral review misses, because each lens changes what counts as friction.

## Contents

- [Rules for using lenses](#rules-for-using-lenses)
- [The lens set](#the-lens-set)
- [Choosing lenses by surface](#choosing-lenses-by-surface)
- [Lenses from the project's own audience](#lenses-from-the-projects-own-audience)
- [Writing a lens finding](#writing-a-lens-finding)

## Rules for using lenses

- **Walk, do not describe.** A lens is applied by doing the primary task step by step under its constraints. A paragraph about who the person is adds nothing to a report.
- **Two or three lenses, chosen for the surface.** More than three repeats findings; fewer than two misses the contrast between expert and newcomer.
- **Every lens finding names an element and a step.** "Struggles with navigation" is not a finding. "Cannot find export: it sits in an unlabelled overflow menu on step 3" is.
- **Lenses add to the scorecard, they do not replace it.** A lens finding that is also a heuristic failure is listed once, under Priority issues, and the lens is noted beside it.
- **No invented audience facts.** Lenses from the project's audience are built only from what the project states (see below).

## The lens set

Each lens lists its situation, what to try, and what counts as a red flag.

### L-A: Expert on a deadline

Uses the product daily and is mid-task with little time.

- **Try:** the primary task using only the keyboard; repeating it three times; doing it for ten items at once.
- **Red flags:** no shortcut for the frequent action; no bulk selection; confirmations on non-destructive steps; preferences that reset each visit; focus lost after an action, so the next keypress goes nowhere.

### L-B: First visit, no context

Arrived from a link, has never seen the product and does not know its vocabulary.

- **Try:** reading only the visible text and deciding what to do first; recovering after the first wrong click.
- **Red flags:** jargon in headings or buttons; icon-only controls; no obvious first step; an empty screen with no guidance; a sign-up demand before any value is shown.

### L-C: Keyboard, screen reader and zoom

Navigates without a mouse, hears the page through a screen reader, or reads at 200 % zoom with reduced motion turned on.

- **Try:** tabbing through the whole task; listening to the label and state of every control; zooming the viewport to 200 %; turning on the reduced-motion setting.
- **Red flags:** focus not visible or out of visual order; custom controls with no name, role or state; status changes that are only visual; content cut off or overlapping at zoom; motion that ignores the reduced-motion preference; colour as the only signal.

### L-D: Small screen, weak signal

On a phone held in one hand, outdoors, on a slow or dropping connection.

- **Try:** the task at 360 px wide; with network throttled to a slow mobile profile; with one interruption mid-flow.
- **Red flags:** targets smaller than 44 by 44 px or crowded together; primary actions out of thumb reach; no feedback while waiting; input lost when the connection drops; text too small or too low in contrast to read in daylight.

### L-E: Interrupted and returning

Starts the task, leaves for an hour (or the session expires) and comes back.

- **Try:** closing the tab mid-form and reopening; returning after a session timeout; using the back button inside a multi-step flow.
- **Red flags:** drafts discarded silently; the flow restarts from step one; no record of what was already done; expired sessions that throw away input instead of re-authenticating in place.

### L-F: Awkward data

Has a long name, a non-Latin script, an empty account, or ten thousand records.

- **Try:** a 60-character name; right-to-left text; zero items; the largest realistic list; text expanded by 40 % as translation often does.
- **Red flags:** truncation with no way to see the full value; layouts that break or overlap; empty states with no next step; tables without pagination, search or sticky headers; hard-coded widths around text.

### L-G: Cautious with something at stake

About to spend money, share personal data or make an irreversible change, and wary.

- **Try:** finding the total cost before committing; finding out what happens to their data; undoing the action afterwards.
- **Red flags:** costs revealed only at the last step; vague consent text; destructive actions styled like safe ones; no confirmation of what was done; no route to a person when unsure.

## Choosing lenses by surface

Start with the pair for the surface type, then add the third lens if the surface has the trait in the last column.

| Surface | Start with | Add when |
|---|---|---|
| Landing or campaign page | L-B, L-D | L-G if it asks for payment or personal data |
| Dashboard or admin tool | L-A, L-C | L-F if it lists records |
| Checkout, billing or account deletion | L-G, L-D | L-E if the flow has more than two steps |
| Sign-up or first-run flow | L-B, L-E | L-C always worth adding for forms |
| Long form or wizard | L-E, L-C | L-F if fields take names or addresses |
| Data table, search or report | L-A, L-F | L-C if rows are interactive |
| Docs or long-form reading | L-B, L-C | L-D if traffic is mostly mobile |

## Lenses from the project's own audience

When PRODUCT.md, DESIGN.md or the project's agent instructions describe the audience, add one lens built from that description, because the stock lenses cannot know the domain.

1. Find a group or situation the description names that no stock lens covers (for example "clinic receptionists checking in patients between phone calls").
2. Write the lens in three lines: situation, what to try, red flags. Draw every detail from the project's text.
3. Label it with its role, not a made-up personal name.

If the project describes no audience, use stock lenses only. An invented audience produces confident findings about people who may not exist.

## Writing a lens finding

Use one line per red flag in the critique's lens section:

`L-C, step 2 (payment form): card expiry is two unlabelled selects; a screen reader announces "combo box, combo box". P1.`

Each line carries the lens, the step and element, what went wrong in observable terms, and the severity from [the severity scale](critique-heuristics.md#severity-scale-p0-to-p3).
