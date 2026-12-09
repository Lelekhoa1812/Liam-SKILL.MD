# Palette and accessibility

Use this file to choose colours for chart marks, check their contrast, pick colour-vision-safe palettes, and handle dark mode. The palette in this skill is a placeholder (neutral blue, burnt orange and grey). Replace it with the owner's brand colours only after they pass the checks below.

## Contents

- 1. The contrast thresholds that matter
- 2. Running the contrast check
- 3. Colour-vision deficiency: what to design for
- 4. Palette types: sequential, diverging, categorical
- 5. Colour-vision-safe palettes
- 6. Placeholder palette and worked example
- 7. Dark mode and multiple backgrounds
- 8. Colour as a supporting cue, never the only cue
- 9. Testing tools and fallbacks
- 10. Source notes and conflicts

## 1. The contrast thresholds that matter

| What is being checked | Requirement | Source |
|---|---|---|
| Essential graphical objects: chart lines, bars, markers, legend swatches, and the parts of a graphic needed to understand it | At least 3:1 against adjacent colours | WCAG 2.2 SC 1.4.11 (S1) |
| Normal text: axis labels, data labels, tooltip text, body text | At least 4.5:1 | WCAG 2.2 SC 1.4.3 (S2) |
| Large text: at least 18 pt, or 14 pt bold | At least 3:1 | WCAG 2.2 SC 1.4.3 (S2) |
| Decorative graphics, gridlines already described by visible text, logos | No requirement under 1.4.11 | WCAG 2.2 SC 1.4.11 (S1) |
| Inactive or disabled controls | No requirement under 1.4.3 | WCAG 2.2 SC 1.4.3 (S2) |

Practical reading of the table: a bar needs 3:1 against the background it sits on; its data label needs 4.5:1 against the background behind the label. A gridline does not need 3:1, but a muted gridline still helps the reader. The 3:1 test is strict: 2.999:1 fails.

Contrast is measured between adjacent colours. A line on a white background needs 3:1 against white. A segment of a stacked bar needs 3:1 against its neighbouring segment as well as the background when the two are hard to tell apart. Where adjacent segments are similar, add white separators or outlines (S11 recommends spacing or white outlines when colours cannot be controlled).

## 2. Running the contrast check

Use `scripts/contrast_check.py` (stdlib only, Python 3.8+):

```
python3 scripts/contrast_check.py --background '#FFFFFF' '#1B6CA8' '#B35A00' '#7F7F7F'
python3 scripts/contrast_check.py --text --background '#1E1E1E' '#E8E8E8'
python3 scripts/contrast_check.py --self-test
```

- No flag: 3:1 threshold, for chart marks and graphical objects.
- `--text`: 4.5:1 threshold, for labels and text.
- `--large`: 3:1 threshold for large text only (18 pt regular or 14 pt bold and up, such as a chart title or a headline number). Axis labels, legends and tooltips are normal text; use `--text` for them.
- `--min R`: a custom threshold.
- Exit status 0 means all pass; 1 means at least one fails; 2 means bad input.

Run the check for each colour against each background it appears on: the plot background, the card background, and any highlight colour used for hover or selection.

## 3. Colour-vision deficiency: what to design for

- Red-green weakness is the most common form of colour-vision deficiency. The EU Data Visualisation Guide (S11) gives about 1 in 12 European men as affected. Blue-based weakness is much rarer, and full colour blindness is very rare.
- Red and green on their own, and red, orange, brown and green together, are inaccessible to a large part of the audience (S11). Avoid them as the only distinction.
- Lightness differences survive colour-vision deficiency and greyscale printing (S11). Design palettes that differ in lightness first and hue second.
- Blue is the safest single colour (S11). For a second colour, orange is the usual partner.

## 4. Palette types: sequential, diverging, categorical

ColorBrewer (S5) organises schemes into three types. Use the type that matches the data:

- **Sequential**: ordered data from low to high (for example, rates, counts, temperature). Light for low values, dark for high values. One hue, or a hue shift from light to dark. Lightness must carry the order, so the scale also works in greyscale.
- **Diverging**: data with a meaningful midpoint (zero, the mean, a target). Two hues with a near-white midpoint, darker at both extremes. Make the midpoint visible in the scale and label it.
- **Categorical (qualitative)**: unordered categories. Hue differs; lightness differs subtly. Keep the count low (see the palette sections below). Pair with direct labels so the reader does not need the hue to identify a category.

Do not use a rainbow scale (no natural order, uneven lightness, poor for colour-vision deficiency). Do not use a sequential palette for categories, or a categorical palette for ordered values.

## 5. Colour-vision-safe palettes

- **Okabe-Ito** (S4): eight colours designed to be distinguishable for people with the common forms of colour-vision deficiency and to print similarly on screen and on paper. Recommended categorical palette when a distinct set of up to eight colours is needed. Values (secondary sites agree; verify against the original page image before relying on them in print):

  | Name | Hex |
  |---|---|
  | Black | #000000 |
  | Orange | #E69F00 |
  | Sky blue | #56B4E9 |
  | Bluish green | #009E73 |
  | Yellow | #F0E442 |
  | Blue | #0072B2 |
  | Vermilion | #D55E00 |
  | Reddish purple | #CC79A7 |

  Checked with `scripts/contrast_check.py` on #FFFFFF: orange (2.25:1), sky blue (2.31:1) and yellow (1.32:1) fail 3:1; bluish green (3.42:1), vermilion (3.87:1), reddish purple (3.06:1), blue (5.19:1) and black pass. Where a failing colour must be used, use it for filled areas with a dark outline, or move it onto a dark background, and re-run the check there.

- **ColorBrewer** colour-blind-safe schemes (S5): the ColorBrewer site has a colour-blind-safe filter. Sources disagree on how many schemes pass it. The EU guide (S11) reports only one categorical scheme with a maximum of four colours; another summary says all sequential schemes pass. Check the filter on the site before quoting a count, and check each scheme with the contrast script.

- **Mixed approach**: use Okabe-Ito for up to about six categories, then group the rest as "Other" or use small multiples. Do not extend a categorical palette beyond what the reader can name.

## 6. Placeholder palette and worked example

Use this placeholder until the owner supplies brand colours. All values were checked with `scripts/contrast_check.py`:

| Role | Hex | Ratio on #FFFFFF | Use |
|---|---|---|---|
| Primary (blue) | #1B6CA8 | 5.59:1 | Main series, focus bars |
| Secondary (burnt orange) | #B35A00 | 4.80:1 | Second series, highlight or alert |
| Neutral (grey) | #7F7F7F | 4.00:1 | Context series, muted bars |
| Gridline (light grey) | #D9D9D9 | 1.41:1 | Gridlines only; fails 3:1, so it must never carry data |
| Text (dark grey) | #222222 | 15.91:1 | Titles and labels |

Worked example for a sequential scale on white: use a single blue ramp with at least four steps that differ in lightness. Check the darkest and lightest steps against the background. Check that adjacent steps differ enough to read in greyscale. Do not rely on hue alone.

Worked example for a categorical set of three series: blue for the focus series, orange for the comparison series, grey for the rest. Label each series directly at its line end or bar end. The grey series is contextual, so it does not need to meet 3:1 if it is not essential; if it is essential, darken it.

## 7. Dark mode and multiple backgrounds

- Check every colour against the dark background as well as the light one. A colour that passes on white can fail on dark grey. For example, the placeholder blue #1B6CA8 gives 5.59:1 on white but 2.98:1 on #1E1E1E, so it fails the 3:1 graphical threshold on dark. A lighter blue for dark mode needs its own check.
- Lightness flips: a palette built for white may need its lightness reversed on dark backgrounds. Do not simply invert the hue.
- Keep the same hue meaning in both modes. A series that is blue in light mode should be blue in dark mode.
- Text on dark backgrounds usually needs a light colour. The dark-mode check should use `--text --background '#1E1E1E'`, with the actual background.
- Test highlight and hover colours on their backgrounds too.

## 8. Colour as a supporting cue, never the only cue

WCAG SC 1.4.1 (S3) says colour must not be the only way to convey information. In charts this means:

- Pair colour with direct labels, position, shape or pattern.
- Use different marker shapes for lines when more than two series are shown.
- Use hatching or pattern fills in print where colour is unreliable.
- Make status indicators use text or an icon alongside colour (for example, "Below target" with a down arrow, not just red).
- Provide the same information in the text route (alt text, table).

## 9. Testing tools and fallbacks

- **Contrast**: `scripts/contrast_check.py` (always available, no dependencies).
- **Colour-vision simulation**: Viz Palette, Sim Daltonism or Color Oracle, named in the EU guide (S11). If none is available, render the chart in greyscale and check that the categories and order still read. Greyscale checks lightness only. It is not a colour-vision simulation, so say so when reporting.
- **Palette source**: the ColorBrewer site (S5). If it is unavailable, use the Okabe-Ito values above, which are fixed and independent of any tool.

## 10. Source notes and conflicts

- The Okabe-Ito hex values above come from secondary sites that agree with each other. The original page (S4) shows the palette as an image, and the text fetch did not return a hex list, so the values are not verified against the primary page image.
- ColorBrewer's colour-blind-safe count conflicts across sources (see section 5). This skill does not quote a count.
- Non-text contrast in SC 1.4.11 is 3:1. Text contrast in SC 1.4.3 is 4.5:1. Sources agree on both.
- The "1 in 12 European men" figure is from the EU guide (S11). Use it as an order-of-magnitude statement, not a precise population figure for a different audience.
