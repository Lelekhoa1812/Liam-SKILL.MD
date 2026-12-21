# HTML patterns and build checklist

Choose the control from the answer you need, then build with native elements. Every pattern below exists in `assets/questionnaire-starter.html`, except repeat groups, which you add only when justified.

## Contents

- Choosing a control
- Single choice
- Multiple choice with a bound
- Short and long text
- Scale
- Ranking
- Date and number
- Conditional follow-ups and routing
- Repeat groups
- Randomisation
- Requiredness
- Steps, progress and focus
- Autosave and restore
- Export
- Timing
- Build and test checklist

## Choosing a control

| You need | Use | Avoid |
|---|---|---|
| One of a few distinct options | Radio group (fieldset, legend) | Dropdown for fewer than 7 options (hides choices on mobile) |
| One of many (country, long list) | Native select | Custom combo boxes |
| A set of applicable items | Checkboxes, optionally with a maximum | A list where the respondent must type a comma list |
| A word or number you cannot predict | Text input | Text input for something that has 5 likely answers |
| A story or explanation | Textarea with visible counter | Required textarea with no hint |
| A judgment on one thing | 1 to 5 scale, ends labelled | 10 or 11 point scales; sliders |
| Relative importance of 2 to 5 items, where trade-offs are the point | Ranking | Rating all items "important" |
| Independent judgments on several items | Separate ratings, or a small table of radio rows with row labels | Ranking when ties are fine |
| A day | Native date input | A custom calendar |
| Several instances of the same thing (sites, systems) | Bounded repeat group | Dynamic ids or JSON typed into text |

## Single choice

- Use radio inputs sharing a `name`, inside `fieldset` with `legend` carrying the question.
- Whole option row is the click target (wrap input and text in `label`), at least 44px tall.
- Add "Something else" with an optional text follow-up (conditional) when options may be incomplete.
- Keep the order meaningful; do not pre-select any option.

## Multiple choice with a bound

Use a maximum only when the decision needs priorities ("Choose up to 3").

- Say the bound in the hint and show a live count ("2 chosen").
- At the limit, disable the unchecked boxes and say why in the count text ("That is the most you can choose. Untick one to change.") Never silently untick something.
- A "None of these" option must stand alone: choosing it should clear others, or the check should reject mixing. Decide which, and say so in the hint.
- Allow zero selected for an optional question; a required one needs at least one.
- If a minimum is needed ("Choose at least 2") apply it only to non-empty answers and explain it in the error.

## Short and long text

- Always a visible `label` or legend, never placeholder-only.
- Set `autocomplete` only where it is truthful (name, email, organisation title).
- Long text: visible counter ("120 of 600 characters"), `maxlength`, announce only near the limit (at about 80 percent and at the limit) so a screen reader is not spoken to per keystroke.
- Warn once, near the first long text, not to include passwords or customers' personal information.
- Use few long texts. They are the highest burden.

## Scale

- 5 points, numbered, endpoint labels in words, one direction through the page.
- Radios in a fieldset; the end labels are in the hint as well as visible, so a screen reader hears "1 is very hard, 5 is very easy".
- Include "Not sure" or "Does not apply" as a separate option when the respondent may not know, and keep it outside the numeric order.
- A scale gives a perception, not a measure of size. Do not average five answers and call it a score.

## Ranking

Use ranking only when:

- there are 2 to 5 items (up to 8 at the outer edge), each distinct and fully comparable on one stated dimension;
- trade-offs are the point and ties are acceptable to forbid;
- you can state the direction ("most important first").

How to build:

- An ordered list (`ol`) of items, each with Move up and Move down buttons whose accessible names include the item ("Move up: Seeing where everyone is"). Disable the buttons at the ends.
- No drag-only interaction. Dragging can be added on top, never instead.
- Announce the new position in a polite status region and keep focus on the button just used (or its sibling when that button becomes disabled).
- Record the order only after it has been touched or confirmed ("Use this order"), so a default order is not mistaken for a choice.
- A rank records relative order, not the distance between items. Do not read "2nd" as "half as important".
- Do not rank people, and do not rank more items than the respondent can hold in mind.

Alternative when ties are fine: "Choose up to 2 that matter most".

## Date and number

- Native date input for a date; add a hint with the format only if the browser may show a text box.
- Ask "roughly when" and allow blank. Do not enforce a date in the past or future unless the logic requires it, and then explain the error.
- Number inputs: state the unit and whether approximate is fine. Do not use `type=number` spinners for IDs, phone numbers or money with commas; use text with a hint.

## Conditional follow-ups and routing

- Show a follow-up only when it applies, directly after its trigger.
- Hidden questions are not validated, not exported and not shown in the review. If the respondent changes the trigger, say whether the earlier answer to the hidden question is kept (recommended: keep it saved, ignore it, and say so in the review note).
- When a question appears or disappears, announce it in a polite status region and do not move focus.
- Base conditions only on choices, presence or absence of an answer, and simple numeric or date comparisons. Do not branch on the contents of free text.
- Keep paths short: at most two levels. Test each path.
- Unanswered, malformed or hidden sources must not make a follow-up appear; fail closed (hidden).

## Repeat groups

Use only when all hold: respondents may report several instances of the same defined thing (for example each existing system, each site); the same few fields apply to each; separate instances change a decision; a finite cap keeps recall manageable.

- Fixed maximum (for example 5 to 8, never unbounded). Say the cap and what to do at the cap ("List the five most important; mention others in the last question").
- One `fieldset` and `legend` per instance ("System 2"), labelled native fields, an Add button that is disabled at the cap, and a Remove button per row with a confirm.
- Stable field ids per row slot; do not generate new question ids dynamically.
- Keep it to 3 to 4 fields per row. If you need more, it is a separate interview.
- Prefer a single multi-select for a bounded list of categories, and a long text for an unusual account.
- Rows hold person-linked data; keep them out of any summary you share without the respondent's knowledge.

## Randomisation

Default is off; keep authored order.

- Randomise only unordered nominal options in single or multi choice (for example "Which tools do you use?"), to spread position effects.
- Never randomise ranking, scales, frequency or agreement lists, anything with a natural order, or the position of "Something else" and "None of these" (pin them last).
- Record the order shown to each respondent in the export if you will analyse it, otherwise the benefit is lost.
- Randomising question order is for a deliberate order study only. Keep consent, instructions, screeners and sensitive sequences fixed. For a discovery interview with a client, do not randomise questions.
- Randomisation spreads bias; it does not remove it.

## Requiredness

- Required only when the PRD is blocked without the answer. In practice 3 to 6 per questionnaire.
- Mark "(required)" and "(optional)" in words in the legend.
- On a failed check: a plain message beside the question, a short summary announced in the status region, focus moved to the first problem.
- Never block on an optional question. Never use "required" to obtain an agreement or to force a rating.

## Steps, progress and focus

- Three to five short steps beat one long page and one question per page. Keep the progress indicator truthful ("Step 2 of 4") and use a native `progress` with a text label.
- On step change, move focus to the new step's heading and update the document title.
- Back always keeps answers. The final step is a review, not a surprise.
- Do not start a timer, auto-advance or auto-submit.

## Autosave and restore

- Save to `localStorage` on every input, wrapped in try/catch; if storage is blocked, say so and tell the person to download before closing.
- Visible note: "Saved on this device". Make it true: say it is this browser only.
- Namespace the storage key and bump its version when question ids or meanings change.
- Restore on load and re-run routing and counters.
- "Clear my answers" asks for confirmation and clears storage, controls, rank order and errors.
- Never store anything sensitive you would not want left on a shared computer. Say so in the intro if the machine may be shared.

## Export

- Generate files client-side with a Blob and a download link. No server, no network.
- JSON: title, export time, array of `{id, question, answer, answerText}`. The id is the stable question id.
- Markdown: one heading per question, answer text beneath, ranking as a numbered list. Human readable for the host.
- Export only active (shown) questions. Say "(no answer)" for skipped ones so omission is visible.
- Tell the respondent exactly what to do with the file. The page cannot send it.

## Timing

- Estimate time from the item mix (see `quality-bar.md`), then test with one real person. Write "about 10 minutes" only if the estimate or test supports it; otherwise say "about 10 to 15 minutes".
- If you measured, record how many people and the range. If not, write "timing not measured" in the review record.

## Build and test checklist

Build:

- [ ] Start from the starter; change only `EDIT` places and the token block.
- [ ] Unique, stable question ids and option values; no duplicates.
- [ ] No external requests (fonts, scripts, images, analytics).
- [ ] `lang` set; title meaningful; one `h1`; steps use `h2`.
- [ ] Every control labelled; errors attached with `aria-describedby`.

Test (record what you actually ran):

- [ ] HTML parses.
- [ ] Complete every path by keyboard only.
- [ ] Trigger each required error and read the message.
- [ ] Pick past the multi-select bound; confirm the count message and recovery.
- [ ] Rank by keyboard; reload; the order and confirmation persist.
- [ ] Type past the long-text limit by pasting; the counter and cap behave.
- [ ] Reload mid-way: restored. Clear: everything resets.
- [ ] Review shows only active questions, Change returns to the right step.
- [ ] Both downloads open and contain the right data, including after a route change.
- [ ] 390px wide: no horizontal scroll; 200 percent zoom: no clipped content.
- [ ] Contrast of every pair with the client's tokens.
- [ ] Reduced motion setting: no animation.
- [ ] Screen reader pass if available; otherwise mark "not tested".
