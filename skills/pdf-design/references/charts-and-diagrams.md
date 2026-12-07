# Charts and diagrams

Read when you are building a chart or diagram for a PDF page.

Goal: charts that are clean, smooth and eye-catching on paper. Clean means nothing that does not carry meaning. Smooth means consistent weights, spacing and alignment. Eye-catching comes from one emphasised element and a clear headline, not from decoration.

## 1. A chart is an argument

- The chart title states the takeaway, not the subject. "[Item] uses most of the monthly budget" beats "Budget by item".
- Every chart answers one question. If a chart needs two questions, make two charts.
- If a table answers the question as well, use the table. Charts pay off when the shape of the data matters: a gap, a ranking, a share, a change over time, or a comparison with a reference line.

## 2. Choosing the chart type

| Question the reader asks | Use | Avoid |
|---|---|---|
| Which is biggest? How do items compare? | Horizontal bar, sorted largest at top | Pie or donut; vertical bars with long labels |
| How much of a total does each part take? | Single stacked bar, at most four segments, labelled | Pie with more than two slices; 3D |
| How is one quantity compared with a limit or target? | Bar with a dashed reference marker at the limit | Gauge or speedometer |
| How has a value changed over time? | Line, or column if the periods are few (four to eight) | Area stacked with many series |
| How do two groups differ across categories? | Grouped horizontal bar with two series, or a table | More than three series on one chart |
| What is the spread of values? | Dot plot or sorted bar | Box plot for an executive audience unless asked |
| Which options score higher on several criteria? | Dot-rating matrix or table | Radar chart |
| Which steps happen in what order? | Flow diagram | Chart with arrows |
| When does each thing happen? | Timeline | Gantt chart with more than about 12 rows in portrait |

Do not use dual value axes. If two measures have different units, give them two charts.

## 3. Direct labelling

- Put the value at the end of each bar or point. Use the same number format as the text.
- Put category names next to the bar, left-aligned, not in a legend, when there are three or fewer series.
- Use a legend only when labels cannot sit on the marks. Place it directly above the chart, in the order of the marks.
- Annotate the one point that matters with a short label on the chart, for example "Current leaning" or "Monthly allowance".
- Label units once in the axis title or the subtitle, not on every tick.

## 4. Baseline and scale

- Bars start at zero. Always. Lines may use a non-zero baseline only when the subtitle says so and the chart shows variation, not totals.
- Axis: four to six ticks, evenly spaced, grey, 8 pt. Omit the axis when values are labelled.
- Gridlines: none, or one hairline in the lightest rule colour. Never heavy grid boxes.
- Keep the same scale across charts that the reader will compare on one page.
- Sort categories by value, unless a natural order exists (time, stage, scale), and keep that order.

## 5. Colour under restraint

- Structure: neutral grey or the brand-dark family for the bulk of the marks.
- Emphasis: one accent colour (the document's accent, or the brand-dark against grey) for the marks the reader must see. Everything else recedes into a neutral.
- Categories with several series: use tints of one hue, or a neutral plus one accent. Avoid a rainbow.
- Sequential data (low to high): one hue in light to dark steps.
- Diverging data (below and above a reference): two hues meeting at a neutral midpoint. Use only when the midpoint means something.
- Never encode meaning by colour alone. Pair colour with a direct label, a pattern, or a position.
- Text contrast on a chart: at least 4.5 to 1 against the background for all labels. Grey value labels still need to pass.
- Orange (`--gap`) marks gaps and risks only. Do not add red or green as status colours; say the status in words.

## 6. Smoothness and rhythm

- Bar thickness about 50 to 60 percent of the category spacing. Keep it identical across the chart.
- Stroke widths: 0.6 to 1 pt for rules and outlines, 1.4 pt for connectors and markers, 2 to 2.2 pt for the one emphasised path. Do not mix widths without a reason.
- Corners: a small radius (rx 4 to 7) on boxes and blocks matches the cards and tiles. Data bars in a quantitative chart stay square-ended, except the score bar component.
- Align labels to a common left edge, and values to a common right edge.
- Leave a clear gap (at least one line height) between the chart and the text around it.

## 7. Eye-catching without decoration

- One emphasised element per chart: the accent bar, the dashed reference line, or the single filled marker.
- The page title (21 pt) carries the takeaway; the figure caption names the figure and its source.
- Use one large numeral (a KPI tile) when a single number is the story.
- Use white space around the chart. A chart with 3 mm of margin on each side looks more confident than one that fills the frame.

## 8. Source, date and status

- Under every chart: a source line (document, section, date), and the status label where it applies (VERIFIED, VENDOR CLAIM, ASSUMPTION). For a chart mixing statuses, label each series.
- Any chart with a projection or an illustrative scenario carries ASSUMPTION in its title or source line.

## 9. SVG construction rules for print

Build charts and diagrams as inline SVG inside the HTML. Chrome prints them as vectors.

1. **1 unit = 1 pt.** Give the SVG a `viewBox` whose width equals the width it prints at, in points: `viewBox="0 0 493 H"` for the full 174 mm content width, `viewBox="0 0 238 H"` inside one `.two` column. Set `width="100%"` and no height; the height follows the aspect ratio. Then `font-size="8"` prints at 8 pt.
2. **Never scale a wide viewBox down.** A drawing made 700 units wide and squeezed into 493 pt prints every label at 70 percent: an 8 pt label becomes 5.6 pt. Redraw at 493 instead. The render script fails any viewBox wider than the content width, and the 8 pt check catches a shrunk narrow one.
3. **8 pt floor.** Every `text` and `tspan` at `font-size` 8 or more, including axis ticks, legends and labels inside boxes. Use 8 for descriptions, 8.5 to 9 bold for labels, 9 to 11 extra bold for titles inside the figure.
4. **Colours from tokens.** `fill="var(--accent)"`, `stroke="var(--rule)"`, `stop-color="var(--accent-bright)"`. No hex values, so the figure follows the palette. Text on a dark or accent fill uses `var(--on-dark)` or `var(--on-accent-soft)`.
5. **Fonts.** Inherited from `svg text { font-family: var(--font) }` in `components.css`. Do not set a family on each element.
6. **Allowed elements.** `rect`, `line`, `path`, `circle`, `polygon`, `text`, `tspan`, `g`, plus `linearGradient` for a fill or wash and `marker` for arrowheads (both print reliably in Chrome). Avoid `image`, `foreignObject`, `filter`, blur and drop shadows. Give gradient and marker ids a unique name per figure (`mapWash`, `loopG`), because ids are global in the page.
7. **Text fit.** Set `text-anchor` rather than measuring. Estimate width at 0.6 x size per character for a wide face (0.5 for Arial) and keep every label inside the viewBox and its box. Break long labels into two `text` lines 11 to 12 pt apart.
8. **Dash patterns.** `stroke-dasharray="3 2"` or `"4 3"` for thresholds, targets and ASSUMPTION markers.
9. **Accessibility.** `role="img"` and an `aria-label` that states the takeaway.
10. **Verify.** Run `build/render.py`. Then read the page PNG: labels must not collide, and the figure must read in greyscale.

Minimal bar against a limit (illustrative):

```html
<svg viewBox="0 0 493 46" width="100%" role="img" aria-label="Usage is 41 percent of the allowance">
  <rect x="0" y="8" width="493" height="18" fill="var(--track)"/>
  <rect x="0" y="8" width="202" height="18" fill="var(--accent)"/>
  <line x1="394.5" y1="2" x2="394.5" y2="32" stroke="var(--brand-dark)" stroke-dasharray="3 2"/>
  <text x="208" y="21" font-size="8.5" font-weight="700" fill="var(--ink)">Used 41%</text>
  <text x="394" y="43" font-size="8" fill="var(--muted)" text-anchor="middle">Limit 80%</text>
</svg>
```

## 10. Flow and layered diagrams

- Equal box sizes within one diagram. Equal gaps between boxes.
- Connect with straight lines only. Avoid diagonal arrows and crossings. If lines must cross, redraw the layout.
- One focal box, filled `--brand-dark` with `--on-dark` text, for the decision or control point.
- Text in boxes at 8 to 9 pt; label at 9 pt bold.
- Patterns ready to adapt: 2x2 map, control loop, staircase, layered stack (`components.md` sections 10 to 14).
- Keep the whole diagram on one page. Do not split a diagram across a page break.

## 11. Checks before delivery

- Every chart has a takeaway title, a direct label on each mark, a zero baseline (for bars), a source line and a status label where it applies.
- No more than one accent colour per chart. No decoration.
- Text is at least 8 pt in print, with a viewBox width equal to the printed width in pt. The chart reads in greyscale.
- Colours come from tokens, so the figure follows the palette.
