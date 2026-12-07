# Chart selection

Use this file to pick a chart type from the data relationship, choose the encoding that the eye reads most accurately, and avoid the common traps. The rules are grounded in the graphical perception studies cited in `sources.md` (S6 to S8), and in Few's and Tufte's practice guidance. Where the research and practice disagree, the conflict is stated at the end.

## Contents

- 1. Start from the question, not the data
- 2. Encoding accuracy: the perceptual ranking
- 3. Choosing by data relationship
- 4. Sorting and ordering
- 5. Chart types to avoid or use with care
- 6. Multiple series and small multiples
- 7. Source conflicts in this area
- 8. Quick decision checklist

## 1. Start from the question, not the data

Name the comparison the reader must make before choosing a type. Ask: is it "which is bigger" (ranking), "how did it change" (time), "what share is this" (part-to-whole), "how is it spread" (distribution), "do these move together" (relationship), or "where is it" (location). The same data can support several charts; the question decides.

Write the finding in a sentence first. If you cannot state the finding, the chart is premature. Return to the user with the question.

## 2. Encoding accuracy: the perceptual ranking

Cleveland and McGill (S6) tested how accurately people decode values from visual encodings. Their ranking, as summarised in the follow-up paper (S7), runs from most to least accurate for quantitative judgements:

1. Position along a common scale (for example, a dot on a shared axis).
2. Position along non-aligned scales (for example, two bars side by side in different facets).
3. Length (bars, with a shared baseline).
4. Angle and slope (pie angles, line slopes).
5. Area (bubbles, treemaps, tiles).
6. Volume, colour saturation and colour shade.

Heer and Bostock (S8) replicated the position and length results on crowdsourced participants and extended the study to areas. Their replication supports the same rough ordering, with length and area judgements being much less precise than position.

Practical consequences:

- Put the main comparison on position or length. A horizontal bar chart sorted by value is the default for ranking.
- Use area and colour for a second, coarser message (for example, a bubble size for population on a map of rates).
- Avoid angle-based encodings (pie, donut) when the reader must compare slices of similar size.

## 3. Choosing by data relationship

### Comparison across categories

- **Horizontal bar chart**, sorted by value, zero baseline. Default choice. Long category names fit without rotation.
- **Vertical column chart** for short category labels and few categories, or when time-like order is implied.
- **Dot plot** when the values are far from zero and the difference matters more than the magnitude. A dot plot avoids the zero-baseline problem and keeps position as the encoding.
- **Grouped bars** only for two or three series. Beyond that, use small multiples.

### Ranking

- Horizontal bars sorted by rank. Highlight the focus items with one accent colour and mute the rest.
- Slope chart for two-point rankings (before and after) when the change in rank is the story.

### Change over time

- **Line chart** for continuous time with a regular interval. Direct label at the line end. Y-axis may start above zero if the range shows meaningful variation and the axis is labelled. See `dashboards.md` and `labels-and-numbers.md` for how to state this.
- **Column chart** for discrete periods (months, quarters) with values that should be compared as totals. Zero baseline.
- **Area chart** only for a single series or a stacked composition that the reader only needs to see in total. Stacked areas with many series hide the middle series.
- **Bar or dot for a point-in-time comparison** between periods. Do not use a line to connect unrelated categories.

### Part of a whole

- **Bars of shares**, sorted, with the total stated. Usually the clearest option.
- **100% stacked bar** for two to four segments across several categories. Put the segment of interest on the baseline, where its length is easiest to read.
- **Pie or donut**: only for a single part-to-whole with two or three slices, clearly different in size, with exact values labelled. Avoid more than three slices and near-equal slices.
- **Treemap**: when there are many parts and the exact values matter less than the rough shape. Label the largest tiles directly.
- **Waffle chart**: for counts of a small number of units out of a total (for example, 37 of 100). Label the total.

### Distribution

- **Histogram** for a single variable with enough observations. Choose bin width so the shape is visible. State the bin width in a note.
- **Box plot** for comparing several distributions. Explain the box and whiskers in a note if the audience is not technical.
- **Strip or dot plot with jitter** for small samples, so every observation shows.
- **Bar chart of means alone** hides the spread. Add the spread or use a distribution plot.

### Relationship between two measures

- **Scatter plot** with an informative axis range (not forced to zero for both axes). Label notable points. Add a trend line only when the relationship is the claim, and state what it is.
- **Connected scatter** only for a time sequence that the reader is expected to follow. Label the start, end and key points.
- **Heatmap** for a matrix of values (for example, two categories by month). Use a sequential palette for one-directional values and a diverging palette with a meaningful midpoint for values around zero. Do not use a rainbow palette.

### Location

- **Choropleth** for rates or normalised values by area. Do not use it for raw counts, which mostly show area size. Use a sequential palette with classed or quantile breaks, and state the breaks.
- **Dot map or symbol map** for counts by point location.
- Provide a sorted bar or table alongside a map for exact comparison. Maps are poor at reading values.

### Flows and hierarchy

- **Sankey** for flows where the magnitude of each flow matters. Keep the number of nodes small. Provide a table if values must be checked.
- **Tree or org chart** for hierarchy. Not a chart for values; use a table with indentation if values are needed.

## 4. Sorting and ordering

- **Categorical comparisons**: sort by value, largest first (or the natural order of the question). Ordering by value makes maxima and minima visible. This is common practice; it is not cited to a primary source in this research. Alphabetical order is acceptable only when the reader will look items up by name; say so in the design.
- **Ordinal categories** (for example, small, medium, large): keep the natural order.
- **Time**: always chronological, left to right or top to bottom.
- **Diverging values** (for example, positive and negative change): sort by value, and keep the zero line clearly visible.
- **Grouped or stacked bars**: keep the same series order in every group, and put the series of interest on the baseline.
- **"Other" category**: place it last regardless of its value, unless it is the focus.

## 5. Chart types to avoid or use with care

| Type | Problem | When it is acceptable |
|---|---|---|
| 3D bars, 3D pies | Perspective distorts length and angle; adds no information | Almost never |
| Dual y-axes | Two scales let the reader find any relationship the author wants; crossing lines imply causation | When two measures with different units must be compared over time, with clear labels, and the claim is only about shape, not crossing points |
| Pie or donut with many slices | Angle and area are hard to compare | Two or three clearly different slices with exact values labelled |
| Radar or spider chart | Area and angle encodings, unequal axis lengths | Rarely; prefer a grouped bar or a small multiple |
| Stacked area with many series | Middle series have no baseline | Two or three series, or a single composition |
| Rainbow colour scale | No natural order; uneven perceived lightness; bad for colour-vision | Avoid |
| Gauge or speedometer | Little space for precision; poor for comparison | Replace with a bullet graph or a number with target (see `dashboards.md`) |
| Word cloud | Size encodes length and area, not reliably read | Only for a casual overview, never for comparison |
| Chart with more than about seven series | Colour and legend overload | Use small multiples or highlight one series and mute the rest |

## 6. Multiple series and small multiples

- Prefer **small multiples** (the same chart repeated for each group, sharing axes) over one chart with many lines. Shared scales are essential; without them the eye compares the wrong thing.
- Highlight one or two series in colour and render the rest in a muted grey. This keeps the focus and avoids colour overload.
- Limit categorical colours to about six on one plot. Beyond that, group the small categories as "Other" or use small multiples.
- Keep the same encoding for the same category in every chart on a page.

## 7. Source conflicts in this area

- **Pie charts.** Spence and Lewandowsky (S9, 1991) found pie and bar charts performed about the same for proportion judgements, with pies slightly ahead on complicated judgements. A review of that literature (S24, secondary) describes Few as strongly against pies. Chosen position: default to bars; allow a pie only for two or three clearly different slices with labelled values. The rule reflects both the research (equal accuracy for simple part-to-whole) and the ranking evidence (bars are better for precise ranking and comparison, see S7 and the 2024 study S19 in `sources.md`).
- **Zero baseline.** Practice (Datawrapper Academy, S12, and Few, S15) says bars start at zero. Correll et al. (S10) say truncation effects depend on intent and scale, and found distortion persists even when signalled. Chosen position: bars at zero, always. Lines may be truncated only with an honest range and labelled axis.
- **Minimal versus rich design.** Tufte's data-ink idea (S17) favours minimalism. The EU Data Visualisation Guide (S11), citing Bateman et al. (S18), notes that embellished charts were remembered better, while minimal versions suit precise reading. Chosen position: minimal for reading values and comparisons; embellishment only when it aids memory and never hides a value.

## 8. Quick decision checklist

- [ ] One-sentence question written.
- [ ] Data relationship named (comparison, ranking, change, part-to-whole, distribution, relationship, location).
- [ ] Chart type is on the default line of the table in `SKILL.md` or justified.
- [ ] Main comparison is on position or length.
- [ ] Sorting follows the rule for this data type.
- [ ] Bars start at zero; line axes are labelled and honest.
- [ ] No 3D, unjustified dual axis, or pie with more than three slices.
- [ ] Series count is manageable or converted to small multiples.
