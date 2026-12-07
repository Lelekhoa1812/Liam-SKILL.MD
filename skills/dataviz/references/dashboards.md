# Dashboards, KPI tiles and interaction

Use this file when building more than one chart, a KPI row, a stat tile, a meter or a dashboard, and when adding interaction such as filters, tooltips, hover or drill-down. The core test is whether a reader can see the state of the thing they monitor within a few seconds, and then find the detail when they need it.

## Contents

- 1. What a dashboard is for
- 2. Layout: one screen, most important first
- 3. KPI tiles and stat tiles
- 4. Meters, gauges and bullet graphs
- 5. Sparklines and trends
- 6. Colour and status on dashboards
- 7. Filters and shared time windows
- 8. Tooltips and hover
- 9. Keyboard, screen readers and drill-down
- 10. Responsive and mobile layouts
- 11. Dashboard checklist
- 12. Source notes and conflicts

## 1. What a dashboard is for

Few (S15, read through secondary summaries because the PDF text could not be extracted) defines a dashboard as a single-screen display of the information needed to monitor a process at a glance. The design goal is to show the state, the change and the exceptions, so a reader knows whether to act. An analysis workspace is a different tool; do not force one into a dashboard.

Before designing, write down:

- The decision or action each viewer takes from it.
- The five to ten measures that matter, and the target or threshold for each.
- The refresh frequency and the time window (today, last 7 days, month to date).
- The audience and the device they will use.

If the list is much longer than ten measures, split it into views by role or question.

## 2. Layout: one screen, most important first

- **Top left is the start of the reading order.** Put the most important measure there, at the largest size. Alternatively, a top row of headline KPIs, then supporting charts below.
- **Group by question, not by chart type.** For example: "Are we on target?" (KPI row), "Why?" (breakdown charts), "What changed?" (trend charts).
- **Show exceptions prominently.** A measure that breaches a threshold should be visible without scrolling.
- **Keep the same time window across the page**, and show it once, near the top. If a tile uses a different window, label it in the tile.
- **Limit the visual elements.** A vendor guide (secondary, not verified against Few's text) suggests about seven or fewer visual elements in a dashboard. Use it as a practical starting point, not a rule.
- **Use whitespace to group.** Separate groups with space and a light background rule rather than heavy borders.
- **Keep chart types consistent** within a view so the reader learns one way of reading.

## 3. KPI tiles and stat tiles

A KPI tile answers: what is the value now, is it good, and is it moving? Build it with these parts, in this order:

1. **Label** with the measure name and unit (for example, "First response time, median").
2. **Value** in large type, at the precision the decision needs (for example, "2.4 h").
3. **Context**: a target, a prior period or a benchmark, with the comparison stated ("target 2.0 h" or "vs last month: +0.3 h").
4. **Status**: a text word and an icon or shape in addition to colour ("Behind target" with an arrow).
5. **Optional trend**: a sparkline (see section 5) for the period.
6. **Footnote** for definition, source or refresh time when the measure is not self-explanatory.

Rules for tiles:

- A number without context is hard to judge. Always include a target, prior period or range, unless the number has an obvious meaning.
- State the time window on the tile itself.
- Do not put a chart in every tile. A number with a target is often enough.
- Use the same number format across tiles (same decimals, same unit style).
- Make the value the largest element; the label and context are smaller.

## 4. Meters, gauges and bullet graphs

- **Gauges and speedometers** take space for little information and make precise reading hard. Avoid them. Few (S15, secondary) argues that bullet graphs are a better replacement for gauges and meters.
- **Bullet graph** (Few's design): a bar for the actual value, a target marker, and background bands for qualitative ranges (for example, poor, fair, good). It shows value, target and range in one compact row. Use it when the target and the bands are the story.
- Bullet graphs need the same rules as bars: the bar starts at zero, bands are labelled, and the target marker is visible at 3:1 contrast against its background.
- For a single number with a clear threshold, a text status ("Within limit") is often more readable than any meter.

## 5. Sparklines and trends

- A sparkline is a small line chart with no axes, used beside a number to show its recent movement. It gives shape and direction, not exact values.
- Use one for a trend that matters and place the current value and period label next to it. A sparkline without the current value is ambiguous.
- Mark the start and end points, or the latest point, so the reader knows what is current.
- Do not truncate a sparkline to exaggerate movement. Use the same vertical scale across the sparklines in a row if they will be compared, and state it if the scales differ.
- Sparkline colour should not carry status alone. Use text for status.

## 6. Colour and status on dashboards

- Use colour sparingly. A dashboard full of coloured tiles competes with itself. Use neutral colours for most elements and one accent for the thing that needs attention.
- Status colours are a common trap: red and green together fail for colour-vision deficiency. Pair every status colour with text and an icon (see `palette-and-accessibility.md`, section 8).
- Use the same colour for the same meaning across the dashboard. If blue means "actual" in one chart, it must not mean "target" in another.
- Check every status and accent colour with `scripts/contrast_check.py` on the tile background, including dark mode if the product supports it.

## 7. Filters and shared time windows

- Put filters at the top, visible, and labelled with what they filter ("Region", "Product line").
- Show the current filter state in text near the charts, so a reader does not mistake a filtered view for the whole.
- A filter that changes the time window should update every tile that shares it. If some tiles are fixed to a different window, label them.
- Avoid filters that silently drop data to zero. Show "No data for this selection" instead.
- Default to the most useful view, and make reset obvious.

## 8. Tooltips and hover

- **Tooltips add detail; they must not carry the essential message.** NN/g's tooltip guidance (S21) notes that information vital to task completion should not be placed in a tooltip, and that hover-only tooltips are inaccessible to keyboard users.
- A tooltip should show the exact value, the label, the unit and the period, for the point or bar under the pointer.
- Tooltip text needs 4.5:1 contrast against its background (S2, text rules).
- Highlight the hovered element and dim the others to show the link, as WARP's interaction guidance suggests (S22, secondary).
- On touch screens hover does not exist. Make the same detail available by tap or by a details panel (S21).
- Do not let a tooltip cover the element the reader is comparing.

## 9. Keyboard, screen readers and drill-down

- **Every interaction must have a keyboard route.** The EU Data Visualisation Guide (S11) says anything possible with a mouse should also be possible with the keyboard. The WARP guidance (S22) adds that interactive elements need visible focus outlines.
- Use semantic controls for filters (for example, `<select>`, radio buttons) rather than custom widgets where possible (S11).
- Avoid complex gestures that have no keyboard equivalent, such as drag-to-select, unless a keyboard alternative exists (S11).
- Provide the same information as a text route: a summary above the dashboard, and a data table or long description for each key chart (see `labels-and-numbers.md`, section 9; W3C WAI S13; WebAIM S14).
- For drill-down, use an overview first, then filter and zoom, then details on demand. This is Shneiderman's information-seeking mantra (S16). Keep the overview readable without the drill-down.
- Test with a screen reader and keyboard only. Testing with the mouse alone misses most of these issues.

## 10. Responsive and mobile layouts

- On narrow screens, stack tiles in priority order. The most important KPI goes first.
- Reduce the number of series and tick labels, not the data's accuracy. Show the full detail in a table or on tap.
- Direct labels may not fit on a small screen. Where a legend is needed, keep it short, ordered like the chart, and use a non-colour cue (S11 notes the legend problem in general).
- Test the most important view at the smallest supported width.

## 11. Dashboard checklist

- [ ] Viewers, decisions and the top five to ten measures are written down.
- [ ] The most important measure is largest and top left, or in the headline row.
- [ ] Every KPI has a target, prior period or range, and a time window.
- [ ] Every tile has a text status alongside any colour.
- [ ] No gauges; bullet graphs or text status used instead.
- [ ] Sparklines are labelled with the current value and period.
- [ ] Colours are checked with `scripts/contrast_check.py` on each tile background.
- [ ] Filters are visible, labelled, and show their current state.
- [ ] Tooltips add detail only; nothing essential is hover-only.
- [ ] Every interaction works by keyboard, and there is a text route to the key values.
- [ ] Checked at the smallest supported width.

## 12. Source notes and conflicts

- Few's dashboard principles (S15) are used here through secondary summaries; the PDF text could not be extracted in this research. The rules that rely on Few (single screen, bullet graphs in place of gauges, bars at zero) should be checked against his book, *Information Dashboard Design*, before quoting Few directly.
- The "about seven or fewer visual elements" guidance is from a vendor document citing Few. It is not verified against Few's text. Treat it as a heuristic.
- Interaction guidance is drawn from the EU guide (S11), NN/g (S21), WARP (S22) and Deque (S23). Their recommendations agree on keyboard parity and on not hiding essential information in hover states. They differ in emphasis; this skill follows the stricter reading.
- The mantra of overview, zoom and filter, then details on demand is from Shneiderman's 1996 paper (S16). The EU guide also applies it to explanatory storytelling (S11).
