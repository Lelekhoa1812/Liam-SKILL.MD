# Output boundary: PDF and HTML companion

Read when you are deciding what a PDF can carry, or whether an interactive HTML companion should accompany it.

## Contents

- [1. What a PDF can and cannot carry](#1-what-a-pdf-can-and-cannot-carry)
- [2. Rule: the PDF carries the static view](#2-rule-the-pdf-carries-the-static-view)
- [3. The HTML companion](#3-the-html-companion)
- [4. Linking the two](#4-linking-the-two)
- [5. What to tell the requester](#5-what-to-tell-the-requester)

## 1. What a PDF can and cannot carry

A PDF is a fixed, printed-style page. The reader cannot change what it shows.

| Carried into the PDF | Not carried into the PDF |
|---|---|
| Static charts and diagrams (vector) | Hover tooltips and values revealed on mouse-over |
| Tables and figures at print size | Toggles, filters, sliders and scenario switches |
| Footnotes and appendix tables that give the detail a tooltip would show | Animation and transitions |
| Links (clickable URLs, internal page links) | Live or refreshed data |
| Bookmarks and a contents list | Embedded JavaScript that the reader depends on |

Do not design a PDF that depends on interaction. If a number is only visible on hover in the HTML, it must also appear in a table or footnote in the PDF.

## 2. Rule: the PDF carries the static view

- The PDF is the record. It shows the view the author chose and states the date and version it reflects.
- For each interactive element in a companion, give the PDF a static equivalent: a default view in the chart, plus a table or appendix that lists the values behind it.
- Do not put JavaScript in the PDF to simulate interaction. It does not survive every viewer and cannot be relied on in print.

## 3. The HTML companion

Offer an HTML companion when the reader is on screen and interaction adds meaning: exploring a score, filtering a grid, trying a setting. The PDF is the record; the companion is a way into the same content.

**Pattern**

1. **Same content, same order.** One section per PDF page or idea, with the same answer-first titles, numbers, evidence tags and source lines. A hero repeats the cover and the three KPI numbers. A sticky section nav replaces page numbers.
2. **One data source.** Keep scores, grid cells and rosters in one JavaScript data block (or generate both files from one file), so the PDF and the companion cannot drift.
3. **Theme-aware tokens.** Use the same role names as `components.css`, plus screen tokens (`--bg`, `--surface`). Define light values on `:root`, dark values under `@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) {...} }` and again under `:root[data-theme="dark"]`. Lift accent and gap text colours in dark mode so they keep 4.5 to 1 contrast. Give `body` an explicit background.
4. **Interaction only where it adds meaning.** Proven patterns:
   - *Toggle:* pick one of several options to see its detail (buttons with `aria-pressed`).
   - *Scorecard:* select a criterion to see its evidence and the question to ask; select a move to highlight the criteria it lifts.
   - *Grid filter:* filter the comparison grid by category or criterion; your own row stays visible.
   - *Map:* hover or focus a point for its rationale; the target and the path stay drawn.
   - *Tuner:* choose a process, move a slider through autonomy levels; levels above the ceiling are striped and cannot be chosen; the outcome text updates.
   The default view of each element equals the PDF's static view.
5. **Phone width works.** Grids collapse to one column at 16 px side gutters, with no horizontal page scroll; wide tables scroll inside their own box.
6. **Accessible controls.** Real `button` and `input` elements, visible labels, `:focus-visible` outlines, status tags visible without hover.
7. **Same date and version line** as the PDF.

**Sharing.** Host the companion where your organisation shares internal pages, and keep it private by default. Give the requester the link; sharing it further is their decision. Load fonts and scripts only from sources your security policy allows, or inline them. The PDF stays static: no JavaScript, and nothing in it depends on the companion.

Rules that still apply:

- Do not put personal, client or confidential data in URL parameters or query strings.
- Keep confidential content out of a companion that will be shared beyond the people entitled to the PDF.

## 4. Linking the two

- On the PDF answer page or sources page, add one line: "Static view. Interactive version: [address], as at [date]." Include the line only when the address is approved for sharing.
- The PDF footer keeps "Prepared [date]". The companion repeats the same date.
- If the companion changes, republish the PDF so that the static view stays in step. State any change in a version note.

## 5. What to tell the requester

- A PDF is printed or emailed and fixed. A companion is for the screen.
- Anything the reader must see is in the PDF, even if the companion also shows it.
- The companion needs an owner, a date and a check against the PDF before it is shared.
