# Harden: make the interface survive real data and real failure

A screen that only works with tidy demo data is unfinished. This playbook finds where the interface breaks under hostile content, slow or failing networks, other languages and impatient people, then fixes each break at its cause. It changes behaviour and resilience, not the visual direction.

## Contents

- [Work order](#work-order)
- [Content that does not fit](#content-that-does-not-fit)
- [Languages, scripts and locales](#languages-scripts-and-locales)
- [Requests, responses and races](#requests-responses-and-races)
- [When a save's outcome is unknown](#when-a-saves-outcome-is-unknown)
- [States people actually reach](#states-people-actually-reach)
- [Input, permissions and gestures](#input-permissions-and-gestures)
- [Keyboard, zoom and forced colours](#keyboard-zoom-and-forced-colours)
- [Stress fixtures](#stress-fixtures)
- [Done means](#done-means)

## Work order

1. List the surface's data sources, user inputs and network calls. Each one is a place reality can disagree with the mock.
2. Generate stress fixtures (below) and load them through the real data path, then note every break with a screenshot or a failing test.
3. Fix in this order: data loss or wrong data shown, blocked tasks, unreadable or overlapping content, missing states, cosmetic breaks. A clipped label matters less than a save that silently vanished.
4. Re-run the same fixtures and checks. Report what was fixed and what was left, with the reason.

## Content that does not fit

Every text container needs a decision for content that is longer, shorter or absent. Make it on purpose, per container:

| Content | Decide | Usual answer |
|---|---|---|
| Headings, names, titles | wrap or truncate | Wrap. Truncate only where a full value is one action away (tooltip, detail view), because hidden text is lost information. |
| Single-line cells and chips | truncate | `text-overflow: ellipsis` with the full value in an accessible name or title. |
| Long unbroken strings (URLs, IDs, hashes) | allow a break | `overflow-wrap: anywhere` on the container, so one token cannot widen the layout. |
| Flex and grid children holding text | let them shrink | `min-width: 0` (or `minmax(0, 1fr)` tracks). Without it a child refuses to shrink below its longest word. |
| Numbers that grow | reserve width | `font-variant-numeric: tabular-nums` and right alignment in tables, so digits line up and widths do not jitter. |
| Empty values | show intent | A dash or "Not set", never a collapsed row that shifts its neighbours. |

Check each fix at the narrowest supported width and at 200 % text zoom; both expose the same overflow faster than a wide screen does.

## Languages, scripts and locales

- **Plan for expansion.** Translated strings often run 30 to 40 % longer than English, and short labels can double. Size buttons and tabs to content, never to a fixed width that fits the English word.
- **Use logical properties** (`margin-inline-start`, `padding-inline`, `inset-inline-end`, `text-align: start`) so a right-to-left layout mirrors without a second stylesheet. Set `dir` on the root and on any island of user content whose direction is unknown (`dir="auto"`).
- **Mirror meaning, not everything.** Arrows that mean "next" and progress bars flip in right-to-left; logos, media controls and charts with a time axis usually do not.
- **Format with the platform's locale APIs** (`Intl.NumberFormat`, `Intl.DateTimeFormat`, `Intl.RelativeTimeFormat`, `Intl.PluralRules`) rather than string concatenation. "1 items" and "3/4/2026" are bugs in someone's locale.
- **Never assemble sentences from fragments.** Word order differs between languages; pass whole messages with placeholders to the translation layer.
- **Test real scripts.** Arabic or Hebrew for direction, a CJK language for line breaking and font fallback, and emoji (including multi-codepoint ones) in every free-text field. Check that the font stack has a fallback for each script the product supports.

## Requests, responses and races

**Map each failure to something the person can do.** A raw status code helps nobody.

| Failure | What the person sees | What they can do |
|---|---|---|
| Offline or network error | The content they had stays visible, with a notice that it may be out of date | Retry, or keep working if edits can queue |
| 400 or 422 validation | The message beside the field it concerns, in plain words | Correct the field; their other input is kept |
| 401 session expired | A sign-in prompt that returns them to the same place | Sign in without losing the draft |
| 403 not allowed | Why, and who can grant access | Request access or go back |
| 404 gone | That the item no longer exists | Navigate to the parent list |
| 409 conflict | That someone else changed it, and what changed | Review and choose which version stands |
| 429 rate limited | That they need to wait, and roughly how long | Retry after the wait, ideally automatically |
| 5xx server error | That it is not their fault | Retry; if it persists, a reference to quote to support |

**Apply a response only if it belongs to the current request.** Aborting a fetch is not enough: the response may already be in flight, a library may ignore the signal, or a cache layer may resolve it anyway. If an older search response arrives after a newer one, the screen shows results for the wrong query. Tag each request and drop any response that is not the latest:

```js
let latest = 0;
let controller;

async function runSearch(term) {
  const ticket = ++latest;          // this request's sequence number
  controller?.abort();              // still worth doing: it saves bandwidth
  controller = new AbortController();
  try {
    const rows = await fetchRows(term, { signal: controller.signal });
    if (ticket !== latest) return;  // a newer request started; discard this one
    render(rows);
  } catch (err) {
    if (ticket !== latest || err.name === "AbortError") return;
    showError(err);
  }
}
```

The same check applies to anything that resolves later than the state it was based on: route changes, tab switches, filters, pagination and websocket replies keyed to a selection. Compare against the current key (request id, route, selected record id), not against "is the component still mounted".

**Stop double submits at the control and at the server.** Disable the submit control and show progress while a write is pending, and send an idempotency key with writes that create or charge, so a repeated request is recognised rather than applied twice.

## When a save's outcome is unknown

A timeout after the request was sent is not a failure. The server may have applied the write, may still be applying it, or may never have received it. Treat this as its own state:

- **Name it honestly.** "We could not confirm this was saved" is different from "Save failed". Telling someone it failed when it succeeded invites a duplicate order or payment.
- **Find out before acting again.** Re-read the resource (or look it up by the idempotency key) and show the real result. Poll on a short, bounded schedule rather than once.
- **Never offer a blind retry for a non-idempotent write in this state.** A "Try again" button on a payment, order, message send or account creation can apply it twice. Offer "Check status" instead, and allow a retry only once the server confirms the first attempt did not land, or when the request carries an idempotency key the server honours.
- **Keep the person's input** until the outcome is known, so nothing has to be retyped.
- **Idempotent writes** (a PUT that sets a value, a toggle to an explicit state) may retry automatically with backoff, because applying them twice changes nothing.

## States people actually reach

Design each of these for every data region, not just the page:

- **Loading:** a skeleton shaped like the content when the layout is known; a spinner only for short, unknown waits. Show it after about 300 ms so fast responses do not flash.
- **Empty:** why it is empty and the next action. "No invoices yet" with "Create invoice" beats a blank table.
- **Filtered to nothing:** different from empty. Say which filter excluded everything and offer to clear it.
- **Partial:** some regions loaded, one failed. Fail the region, not the page.
- **Stale:** data shown from cache while a refresh runs or after it failed. Say so, with the time it was last fetched.
- **Large:** thousands of rows. Paginate or virtualise, keep headers sticky, and test scroll and selection at that size.
- **Permission-limited:** controls the person cannot use are hidden or disabled with a reason, consistently across the product.

## Input, permissions and gestures

- **Validate on the client for speed and on the server for truth.** Client rules can be skipped; the server must reject what the client should have caught, and the interface must show that rejection beside the field.
- **Respect constraints in the control:** `maxlength`, `inputmode`, `autocomplete` tokens and the right input type cost nothing and prevent whole classes of bad input.
- **Paste and autofill must work.** Masks that fight pasted values, or fields that block paste, push people to give up.
- **Device permissions** (camera, location, notifications) need a pre-prompt explaining the benefit, and a path that still works when the person says no.
- **Interrupted gestures:** custom sliders, drag handles and swipe areas must recover when a drag is cancelled. Handle `pointercancel` and `lostpointercapture`, release capture when the pointer leaves the window, ignore a second touch mid-drag, and leave the control usable for the next drag. Test by releasing outside the control, switching apps mid-drag, and scrolling across it.

## Keyboard, zoom and forced colours

- Every action reachable by mouse is reachable by keyboard, in a sensible order, with a visible focus indicator.
- Focus moves into dialogs when they open and returns to the trigger when they close.
- At 200 % zoom and at 400 % (reflow at 320 CSS px wide) nothing is clipped and nothing needs two-dimensional scrolling except data tables and maps.
- In forced-colours mode, state still reads: use real borders or outlines (a transparent outline becomes visible there) rather than background colour alone.
- Error and status messages are announced, for example through a live region, not only shown.

## Stress fixtures

Hand-picked test data hides the cases nobody thought of. Generate fixtures instead, and make them repeatable:

1. **Build a generator with a fixed seed**, so the same seed always produces the same data and a failure can be replayed exactly. Record the seed in the test name or report.
2. **Cover the hostile cases on purpose,** mixed with ordinary records:
   - very long names, titles and descriptions, including one unbroken 200-character token;
   - empty strings, missing optional fields and empty lists;
   - very large and very small numbers, negative values, many decimal places;
   - right-to-left text, mixed-direction text, CJK and emoji;
   - missing, slow or broken images and avatars;
   - dates at month, year and time-zone boundaries;
   - one item, exactly one page of items, and many thousands.
3. **Feed the fixtures through the real data-loading path** (the same API client, store and serialisation the product uses, with the network mocked at its edge), not straight into a component. Many breaks live in parsing, sorting and formatting, which a component-level fixture skips.
4. **When a fixture breaks the interface, shrink it.** Remove fields and records one at a time, re-running after each, until only the fields that cause the failure remain. A failing case of "one record, name is 180 characters with no spaces" is a bug report; a 400-record dump is not.
5. **Keep the shrunken case as a regression test** and fix the cause (the container, the formatter, the parser), not the fixture.

## Done means

- Every fixture category above renders without overlap, clipping of essential content or layout shift, at the narrowest and widest supported sizes.
- Every network call has a designed loading, error and (for writes) outcome-unknown state, and late responses cannot overwrite newer ones.
- Writes that create or charge cannot be applied twice by a double click or a retry.
- Keyboard, zoom, forced colours and one right-to-left language have been checked on the changed surfaces.
- Run [`scripts/ui_lint.py`](../scripts/ui_lint.py) over the changed files and fix or justify every finding.
- The report lists what was hardened, what was deliberately left, and the fixture seed used.
