# Layout and copy rules

Load before any UI edit (the craft floor points here) and when reviewing a page's structure. These are checks on the built result, at the widths listed under Verify. They sit alongside the craft floor and never override the committed visual world or the brief.

## Page kind decides the page

Name the page kind on the plan's first line. It decides what leads.

| Page kind | What leads | Notes |
|---|---|---|
| Software or app | The product's own interface, shown working | One primary action. No decorative effects by default; the surface's signature move is the one exception. |
| Physical product | Photographs of the product, in use and close up | Show the product large. One view per section. |
| Place (shop, cafe, venue) | Photographs of the place, opening times, how to get there | Practical facts come first. |
| Service (firm, clinic, studio) | The people, the outcomes, how to start | One clear contact action. |
| Showcase or game | The work itself, at full size | Minimal chrome. |

## Sections

- One idea per section. The heading names that idea.
- A section is one or two screen heights at desktop size. No section starts inside another.
- Left and right content edges are equal and consistent across sections.
- Vary the rhythm through the content inside the edges, not the edges themselves.

## Visuals

- Every image, chart, and visual renders at every width under Verify. No empty boxes, no missing images.
- No caption or description under an image unless it gives information the image cannot.
- Real content only. Where demonstration content is needed, label it as synthetic. A placeholder image is never presented as final.

## Cards and containers

- No card inside a card. Other containers nest at most two levels deep.
- One card style per page.
- A card that is a link lifts about 2 px on hover, and the whole card is the target.

## Motion ranges

- On the web, on hover-capable devices: a link card lifts up to 2 px, and an image inside its frame zooms to at most 1.03. Buttons show press feedback.
- Routine state changes take 150 to 300 ms; layout or view transitions 300 to 500 ms, per the timing table in animate.md. Animate transform and opacity first.
- No fade-in on scroll for cards or rows. One entrance on the hero is enough.
- No tilt effects, auto-advancing carousels, or timed tabs unless the brief asks for them.
- Reduced-motion settings get a reduced experience that still shows state changes, not a broken one.

## Controls

- On the web, targets are at least 44 by 44 CSS px; on iOS, 44 pt; on Android, 48 dp (see the native references). Keep at least 8 px between a tap target and any other target.
- At most two button styles on any one page: primary and secondary. A design system may define more, but a page does not mix them.
- One primary action on the first screen.
- Every interactive element has designed hover, focus-visible, active, and disabled states.

## Forms

- Labels stay visible. Placeholder text never replaces a label.
- Each error appears under its own field and says how to fix it.
- A confirmation appears only after a real submission succeeds.
- Required fields are marked in text, not only with a colour or an asterisk alone.

## Copy

- Headings name things. Buttons state a verb and an object: "Save changes", not "Submit".
- No lorem ipsum, no "insert text here", and no sample names presented as real content.
- Do not invent figures, reviews, customers, awards, or certifications. An assumed fact is marked for the user to confirm.
- One fact lives in one place. Repeat it only where the reader needs it at that point.
- Test the copy at real lengths, including long names and empty states.

## Verify

On the web, render at 1440, 1024, 768, 390 and 320 px wide. This is the full checklist; a first batched round may use fewer widths, but the final check covers all five. Check that nothing overlaps or clips, that there is no horizontal scroll at 320 px, that the first screen ends cleanly, that split layouts stack text first, that navigation works at every width, and that links reach real destinations. On a native platform, check the device classes in that platform's reference.
