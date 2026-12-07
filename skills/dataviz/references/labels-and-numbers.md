# Labels and numbers

Use this file for titles, subtitles, direct labels, axes, number formats, units, rounding, and alt text. Most chart errors that readers notice are here: a title that does not match the data, an axis with no unit, a rounded tick that repeats, or a chart that cannot be read without its colours.

## Contents

- 1. Titles, subtitles and notes
- 2. Direct labels and legends
- 3. Axes: what they must show
- 4. Gridlines and tick marks
- 5. Number formats
- 6. Units, scale words and rounding
- 7. Percentages, changes and negatives
- 8. Dates and time
- 9. Alt text and text alternatives
- 10. Source notes and conflicts

## 1. Titles, subtitles and notes

- **Title states the finding.** "Support tickets fell 18% after the self-service launch" tells the reader what to look for. "Support tickets by month" describes the chart and leaves the reader to find the message. Use the descriptive version only in a data exploration tool where the user wants to explore.
- **Subtitle gives the measure, unit, period and scope.** For example: "Median time to first response, business hours, Jan to Jun 2026, all regions".
- **Source and date note** below the chart when the numbers come from outside the immediate document. Include the data cut-off date if the data changes.
- **Definitions in a note**, not in the title, when a term may be ambiguous (for example, "active user", "churn", "bin width").
- Keep the claim in the title true for the data plotted. If the chart shows a subset, the title must say so.

## 2. Direct labels and legends

- Put the series name at the end of the line or next to the bar it describes. The EU Data Visualisation Guide (S11) notes that legends make the reader look back and forth and fail for colour-blind readers and greyscale printing; direct labels avoid this.
- Where labels collide, reduce the series count, space the labels, or use small multiples. The same guide warns that direct labelling becomes hard when many elements sit close together (S11).
- Where a legend is unavoidable (for example, a map with many classes, or a responsive chart that cannot fit labels), place it near the chart, order it to match the visual order, and add a non-colour cue.
- For a time series, placing the y-axis on the right can suit the most recent values, which readers look at first (S11). Keep the axis labelled.
- Data labels on bars: place the value at the bar end or inside it, in text with 4.5:1 contrast against its background. Do not label every point of a dense line; label the points the story depends on.

## 3. Axes: what they must show

- **Every axis has a label** with its unit (for example, "Revenue (AUD, thousands)" or "Share of respondents (%)"). An unlabelled axis makes the chart meaningless (S11).
- **Bars start at zero.** Length must represent value. If a bar's baseline is not zero, it is a dot plot or a truncated chart, and it should be presented as such. See `chart-selection.md`.
- **Line charts may use a non-zero baseline** when the range shows meaningful variation. Make the range visible in the tick labels, do not exaggerate small changes, and say so in the note if the change would otherwise look large. Correll et al. (S10) found that truncation inflates perceived effect size even when it is signalled, so the choice needs a reason. Use a range that matches the scale of the effect that matters to the decision.
- **Scatter plots** do not need zero on both axes. Choose ranges that show the spread of the data. Label the scale units.
- **Dual y-axes**: avoid. If unavoidable, label both sides with their units and colours, and do not imply a relationship from crossing lines.
- **Tick count**: 2 to 8 labels for numerical and date axes, depending on space, label length and the precision needed (S11). Fewer is better for small charts.
- **Axis lines**: often unnecessary, especially on bar charts (S11). Remove them unless they help the reader find the baseline.

## 4. Gridlines and tick marks

- Gridlines help readers look up values. Mute them: light grey, thin, transparent or dashed (S11). They must never be the only way to read a value.
- Do not place gridlines so dense that they compete with the data.
- Gridlines that are decorative (not needed to read values) can be removed. Their contrast is not covered by WCAG 1.4.11 (S1), but a lighter gridline is still cleaner.
- Tick marks are rarely needed. Remove them unless they aid reading a scale.

## 5. Number formats

- **Thousands separators** for numbers of four digits or more (for example, 12,500). Use the separator that matches the audience's locale. The EU guide (S11) notes that English uses commas, many languages use dots or spaces, and some regions group in units of 10,000. Do not mix conventions on one page.
- **Decimal separator** follows the locale, for example a comma in many European countries (S11). Check the audience before writing 1.5 or 1,5.
- **Precision matches the data.** Do not show more decimal places than the measurement supports. A rate of 12.4% from a sample of 40 does not justify two decimals. Keep the same number of decimals along an axis.
- **Trailing zeros** on axis labels are usually unnecessary. A secondary search result (not opened in full, not a cited primary source) makes this point; treat it as practice, and keep consistent precision within a series.
- **Currency**: use the symbol and code for the audience. State the currency in the axis label or subtitle when more than one currency could be assumed.
- **Compact notation** (k, M, B, or words such as "2.5 billion") saves space. The EU guide (S11) notes that prefixes can be ambiguous (for example, M for millions is confusing in French) and that screen readers may mispronounce them. Use compact notation on axes and tiles, and write the full value in a note or table where exactness matters.
- **Positive growth**: a "+" sign helps the reader see direction (S11).
- **Avoid scientific notation** outside academic contexts (S11).

## 6. Units, scale words and rounding

- **Put the unit in the axis label or the tile label**, not the tick. "Revenue (AUD, thousands)" with ticks of 300, 600, 900 is clearer than ticks of 300,000 with no unit. If you rescale the tick labels, the axis title must say so (S12).
- **Rounding can mislead the ticks.** A Wikimedia Phabricator report (S20) describes rounding ticks to whole millions so that distinct values looked like duplicates, and suggests one decimal place instead. Use enough precision that every tick is distinct, for example 1.2M, 1.5M, 1.8M rather than 1M, 2M, 2M.
- **Rounded shares.** When rounded shares must add to 100%, a note saying "may not sum to 100% due to rounding" is the honest option. Adding a digit of precision to the labels can also resolve the mismatch; this is a secondary search-result claim, not verified against a primary source.
- **Round at the end.** Keep full precision in the calculation and round only for display.
- **Keep the unit consistent** across a page. Do not show revenue in dollars on one chart and thousands of dollars on the next without saying so.

## 7. Percentages, changes and negatives

- **State the denominator.** "23% of respondents" is incomplete without the base (for example, "of 412 respondents who answered"). For small bases, show counts as well.
- **Percentage point vs percent change.** A move from 10% to 15% is +5 percentage points and +50% change. Use the term that matches the claim, and label the chart accordingly.
- **Changes**: show the sign and the period. "+4.2 pts vs Q2" is clearer than "4.2".
- **Negatives**: use a minus sign (−) rather than a hyphen where the font allows, and keep the zero line visible on diverging charts.
- **Percent of what**: a share of a total sums to 100% only if the categories are exhaustive. Say if they are not.

## 8. Dates and time

- Use an unambiguous date format in labels and notes. Write month names or ISO dates (2026-03) rather than 03/04, which reads differently across regions.
- Use the same time granularity across a dashboard, or state the change clearly.
- Mark the period (for example, "year to date", "last 12 weeks") in the subtitle or tile label.
- Mark incomplete periods (for example, "March to date") so readers do not compare a partial month with a full one.
- Use a consistent time zone for timestamps and state it.

## 9. Alt text and text alternatives

Charts are complex images. The W3C WAI guidance (S13) describes a two-part text alternative:

1. **Short description** that identifies the chart type, subject and scope, and points to the long description. Example: "Horizontal bar chart of monthly active users by region, Jan to Jun 2026. Long description below."
2. **Long description** that carries the essential information: the key values, relationships, trends and any notable outliers. Write the finding first, then the supporting numbers. A table is often the clearest form for structured data.

Placement options (S13): a visible text link next to the chart, the long description within the same page section, a `<figure>` with a `<figcaption>`, or `aria-describedby` for text-only descriptions. Use `aria-describedby` only for text that does not need headings or tables, because screen readers do not convey those through the link.

For data tables (S14):

- Use `<th>` for row and column headers, with `scope="col"` or `scope="row"`.
- Add a `<caption>` as the first child of the table.
- Avoid blank header cells, spanned cells and multiple header levels where possible.
- Do not use the `summary` attribute (S14).
- Use percentage widths rather than fixed pixel widths, and avoid fixed cell heights so text can expand (S14).

Alt text rules:

- Do not begin with "Image of" or "Chart of". State the chart type and the message.
- Do not describe colours unless the colour carries meaning, and then describe the meaning, not the colour.
- Keep the short description under a sentence or two. Put the detail in the long description.
- For decorative charts (already fully described in text), mark them as decorative and do not repeat the data.

## 10. Source notes and conflicts

- The rule that bars start at zero comes from practice guidance (S12 title, S15 secondary) and the perceptual research on length judgements (S6, S7). Truncated lines are treated under the Correll et al. caution (S10).
- The 2 to 8 tick rule comes from the EU guide (S11). Other guides differ on exact counts; the rule is a starting point, not a standard.
- The Datawrapper number-format article (S12) describes separator and abbreviation codes; the secondary summary used here did not open the full article. Verify the exact format codes against the Datawrapper academy article before quoting them.
- The "right-align numeric columns in tables" convention is common practice in data tables but was not verified against a cited source in this research. Treat it as a default, not a cited rule.
