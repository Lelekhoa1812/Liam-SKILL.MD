# Distill

This playbook removes what stands between users and the job they came to do. It is editing, not feature removal: the result does the same job with fewer things to read, choose and decode.

Ask first, if the code and product context do not settle it: what is the one task this surface exists for, and which features are contractually or legally required to stay?

## Name the job

Write one sentence: "People come here to <task>." Everything on the surface either serves that sentence, supports a secondary task the product genuinely needs here, or is a candidate for change. If you cannot write the sentence, the surface may be doing two jobs and should perhaps be two surfaces; raise that with the user rather than cutting blindly.

## Make an inventory

List every visible element: headings, text blocks, buttons, links, inputs, icons, badges, borders, cards, images, banners. Give each one a decision and a reason.

| Decision | Use when | Example |
|---|---|---|
| Keep | it serves the main task directly | the search field on a search page |
| Merge | two elements say or do the same thing | an "Edit" button and an edit icon on the same row |
| Defer | it is needed sometimes, not at first sight | advanced filters behind a "More filters" control |
| Move | it belongs to another surface | account settings links on a checkout page |
| Remove | it serves no task and encodes no hierarchy | a decorative divider between two already-separated sections |

The table goes in the report so the user can see and reverse any call.

## What usually goes first

1. Repeated information: a heading and an intro that say the same thing, a toast that repeats an inline message.
2. Containers that only group: a card around a single item, cards inside cards, borders around sections that spacing already separates.
3. Competing calls to action: two or more filled buttons in one view. Keep one primary; demote the rest to secondary or text style.
4. Decoration that encodes nothing: shadows, gradients, background shapes and icons that do not show state, grouping or priority.
5. Style variety without purpose: extra font sizes, weights and colours that do not map to a role.
6. Steps that ask for what the system already knows or could default.

## What never goes

- Information people need to make the decision on this screen (price, fees, deadlines, consequences).
- Error recovery and undo.
- Labels, accessible names and focus states. A cleaner look never justifies an unlabelled icon button.
- Hierarchy. If every element ends up the same weight, the page got harder to read, not simpler.
- Genuine domain complexity. A tax form or a mixing desk needs its fields; distil their presentation, not their existence.

## Targets for the result

These are defaults for Operate and Read surfaces; a strong brief can override them.

- One primary action per view or per clearly separated region.
- Body text in one family, at most four or five sizes across the surface, each mapped to a role.
- One accent colour plus the status colours.
- One spacing scale; no one-off gaps.
- Nesting depth of visual containers no more than two.
- Deferred content sits behind a control that names what it reveals ("Show 6 more fields"), not a vague "More".

## Copy

- Cut each block to the sentence that carries the decision. Keep the reason only if users would act differently without it.
- Prefer the active voice and the user's words.
- Remove hedging, filler and marketing language from task screens.

## Code

- Delete styles, components and assets that the cut elements leave unused.
- Collapse component variants that differ only cosmetically; if three variants cover nearly every use, the other nine are debt.
- Flatten wrapper elements that exist only to hold a border or a background that is now gone.

## Record what moved

For every element that was removed, deferred or moved, note where it went or why it went. If a feature lost its visible entry point, say how people reach it now. The user may want to watch support requests or analytics for it after release.

## Checks

- [ ] The one-sentence job is in the report, and the primary action serves it.
- [ ] Every removed or deferred element appears in the inventory table with a reason.
- [ ] Every task that was possible before is still possible, and how to reach it is stated.
- [ ] Labels, focus states and error recovery are intact.
- [ ] A first look at the screen lands on the primary content and action.
- [ ] Unused code from the cuts is deleted.

Then run [polish](polish.md) for the final pass.
