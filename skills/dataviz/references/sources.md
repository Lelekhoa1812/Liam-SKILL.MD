# Sources

Each source has an ID (S1 to S24) used in the other reference files, the URL, and the specific point this skill took from it. Points are paraphrased. Entries marked **primary** were opened and read; entries marked **secondary** were read only through search snippets or third-party summaries, and should be checked against the original before the rule is quoted to anyone outside this skill.

## Contents

- 1. Accessibility standards (S1 to S3)
- 2. Colour (S4, S5)
- 3. Graphical perception (S6 to S9)
- 4. Axes and truncation (S10)
- 5. Practice guides (S11 to S12)
- 6. Alt text and tables (S13, S14)
- 7. Dashboards (S15, S16)
- 8. Data-ink and chartjunk (S17, S18)
- 9. Pie and bar evidence (S19, S24)
- 10. Numbers and rounding (S20)
- 11. Interaction (S21 to S23)
- 12. Source conflicts and gaps

## 1. Accessibility standards

- **S1. WCAG 2.2, Understanding SC 1.4.11 Non-text Contrast (Level AA)**
  https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html (primary)
  Point used: essential graphical objects, including a line on a graph, need at least 3:1 against adjacent colours; the threshold is strict (2.999:1 fails); decorative graphics and information already in text are not covered; logos and inactive controls are exempt.

- **S2. WCAG 2.2, Understanding SC 1.4.3 Contrast (Minimum)**
  https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html (primary)
  Point used: normal text needs 4.5:1; large text (18 pt, or 14 pt bold) needs 3:1; incidental text and logotypes are exempt.

- **S3. WCAG 2.2, Understanding SC 1.4.1 Use of Color**
  https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html (primary)
  Point used: colour must not be the only visual means of conveying information; it can be used if paired with another cue such as text, shape or pattern.

## 2. Colour

- **S4. Okabe and Ito, Color Universal Design**
  https://jfly.uni-koeln.de/color/ (primary page read; palette values secondary)
  Point used: the eight-colour palette is designed to be unambiguous to people with colour-vision deficiency and to print similarly on screen and paper. The page shows the palette as an image and the text fetch did not return the eight hex values. The hex values in `palette-and-accessibility.md` come from several secondary sites that agree; verify against the original image before print use.

- **S5. ColorBrewer, Learn More: schemes**
  https://colorbrewer2.org/learnmore/schemes_full.html (primary for scheme types); Harrower and Brewer (2003), "ColorBrewer.org: An Online Tool for Selecting Colour Schemes for Maps", The Cartographic Journal 40(1), 27-37 (secondary: citation via search results)
  Point used: sequential schemes map light to low and dark to high; diverging schemes have a light midpoint and dark extremes; qualitative schemes use hue, with subtle lightness differences. The colour-blind-safe filter is described in secondary sources only; the count of schemes that pass it conflicts (see section 12).

## 3. Graphical perception

- **S6. Cleveland, W. S. and McGill, R. (1984), "Graphical Perception: Theory, Experimentation, and Application to the Development of Graphical Methods", Journal of the American Statistical Association 79(387)**
  URL not retrieved in this research (secondary: citation via search results). Point used: the ten elementary perceptual tasks and the basis of the position, length, angle and area ordering.

- **S7. Cleveland, W. S. and McGill, R. (1986), "An experiment in graphical perception", International Journal of Man-Machine Studies**
  https://vis.arc.vt.edu/%7Enpolys/projects/safas/science.pdf (secondary: abstract and text read through search results; the file name says "science" but the paper is the 1986 article)
  Point used: the ranking for quantitative judgements: position most accurate, then length, then angle and slope, then area. Verify exact wording against the paper.

- **S8. Heer, J. and Bostock, M. (2010), "Crowdsourcing Graphical Perception: Using Mechanical Turk to Assess Visualization Design", CHI 2010, pp. 203-212**
  https://hci.stanford.edu/publications/paper.php?id=142 (secondary: summary via search results)
  Point used: crowdsourced replications of the position and length results, and new experiments on area; supports the same rough ordering of encodings.

- **S9. Spence, I. and Lewandowsky, S. (1991), "Displaying proportions and percentages", Applied Cognitive Psychology**
  https://search.worldcat.org/oclc/5153258999 (secondary: catalogue record and summary)
  Point used: pie and bar charts performed about the same for proportion judgements, with pies slightly ahead on complicated judgements; both beat tables.

## 4. Axes and truncation

- **S10. Correll, M., Bertini, E. and Franconeri, S. (2020), "Truncating the Y-Axis: Threat or Menace?", CHI 2020**
  https://arxiv.org/abs/1907.02035 (primary abstract read)
  Point used: a y-axis that does not start at zero can exaggerate effect size; truncation's subjective impact persisted across designs even when truncation was signalled; the advice is to judge by the scale of the effect that matters rather than adopt a blanket rule.

## 5. Practice guides

- **S11. European Data Visualisation Guide (European Commission, data.europa.eu)**
  Pages read (primary):
  - Direct labelling: https://data.europa.eu/apps/data-visualisation-guide/direct-labelling
  - Accessible colour palettes: https://data.europa.eu/apps/data-visualisation-guide/accessible-colour-palettes
  - Axes, grids and legends: https://data.europa.eu/apps/data-visualisation-guide/axes-grids-and-legends
  - Number formatting: https://data.europa.eu/apps/data-visualisation-guide/number-formatting
  - Accessible interactive visualisation: https://data.europa.eu/apps/data-visualisation-guide/accessible-interactive-data-visualisation
  - Chartjunk and data-ink: https://data.europa.eu/apps/data-visualisation-guide/chart-junk-and-data-ink-minimalistic-vs-rich-design

  Points used: legends fail for colour-blind readers and greyscale and direct labels avoid this; direct labels become hard with many close elements; the right-hand y-axis suits recent values in time series; "Without axis labels, a visualisation is meaningless"; 2 to 8 labels on numerical and date axes; muted gridlines; red-green deficiency about 1 in 12 European men; avoid red, orange, brown and green together; use lightness differences; blue is the safest single colour; ColorBrewer, Viz Palette, Sim Daltonism and Color Oracle as tools; use compact notation with care (prefix ambiguity and screen readers); English thousands separators are commas, others differ; "+" sign for growth; avoid scientific notation outside academic contexts; keyboard parity for interactive charts; minimalism suits precise reading, embellishment suits engagement and memory.

- **S12. Datawrapper Academy**
  Column and bar chart articles: https://academy.datawrapper.de/category/75-column-charts (primary for the title "Why our column and bar charts start at zero (or below)"; body not read)
  Number formats: https://www.datawrapper.de/academy/custom-number-formats-that-you-can-display-in-datawrapper (secondary: snippet)
  Point used: the zero-baseline rule for columns and bars is stated as the house position; custom number formats add thousands separators and abbreviations. The body of the zero-baseline article was not read, so the reasoning is not verified.

## 6. Alt text and tables

- **S13. W3C WAI, Complex images tutorial**
  https://www.w3.org/WAI/tutorials/images/complex/ (primary)
  Point used: a complex image needs a short description pointing to a long description; the long description gives the values, relationships and trends; placement options (visible text link, same-page section, figure with figcaption, aria-describedby for text-only descriptions).

- **S14. WebAIM, Accessible Data Tables**
  https://webaim.org/techniques/tables/data (primary)
  Point used: th for row and column headers, scope on every th, a caption as the first child of the table, no blank header cells, avoid spanned cells and multiple header levels, avoid the summary attribute, percentage widths and no fixed cell heights.

## 7. Dashboards

- **S15. Few, S. (2007), "Why Most Dashboards Fail", Perceptual Edge**
  https://blogs.ischool.berkeley.edu/i247s13/files/2013/02/WhyMostDashboardsFail.pdf (secondary: the PDF text could not be extracted in this research; points taken from secondary summaries)
  Point used: a dashboard is a single-screen display for monitoring at a glance; bullet graphs replace gauges and meters; bars start at zero (listed among common mistakes in a secondary summary of Few's list). Check Few's book *Information Dashboard Design* before quoting directly.

- **S16. Shneiderman, B. (1996), "The Eyes Have It: A Task by Data Type Taxonomy for Information Visualizations", IEEE Symposium on Visual Languages**
  https://webspace.science.uu.nl/~telea001/uploads/VACourse/Shneiderman96.pdf (secondary: summary via search results)
  Point used: the overview first, zoom and filter, then details on demand mantra.

## 8. Data-ink and chartjunk

- **S17. Tufte, E. (1983), The Visual Display of Quantitative Information (data-ink and chartjunk)**
  Read through the EU guide (S11) and a secondary summary; Few's critique read through the title of his 2011 newsletter, https://webspace.science.uu.nl/~telea001/uploads/VACourse/Few11.pdf (not opened)
  Point used: Tufte's data-ink ratio is a useful default; Few argued the definition of chartjunk was too loose; empirical evidence on data-ink is mixed, so the rule is conditional.

- **S18. Bateman, S. et al. (2010), comparison of embellished and minimal charts**
  Cited in S11 (primary cite not opened).
  Point used: embellished charts were better remembered after three weeks, though the study did not measure how accurately values were read.

## 9. Pie and bar evidence

- **S19. Study on part-to-whole and ranking accuracy, SAGE Information Visualization (2024)**
  https://journals.sagepub.com/doi/10.1177/14738716241259432 (secondary: search summary)
  Point used: bar charts were more precise for ranking; all chart types were about equally accurate for part-to-whole.

- **S24. "Visual cues in estimation of part-to-whole comparison", arXiv 1908.00630**
  https://arxiv.org/pdf/1908.00630 (secondary: search summary)
  Point used: pie charts give natural anchors at 0, 25, 50, 75 and 100 percent; a review describes Few as strongly against pies, and accepts that bars help accurate estimation when there is a quantitative scale.

## 10. Numbers and rounding

- **S20. Wikimedia Phabricator task T383109, rounding of chart ticks**
  https://phabricator.wikimedia.org/T383109 (secondary: search snippet)
  Point used: rounding ticks to whole millions made distinct values look like duplicates; keeping one decimal place was suggested.

## 11. Interaction

- **S21. Nielsen Norman Group, Tooltip Guidelines**
  https://nngroup.com/articles/tooltip-guidelines (secondary: search snippet)
  Point used: hover-only tooltips are inaccessible to keyboard users; information vital to task completion should not be placed in a tooltip; tooltips are not available on touch screens.

- **S22. WARP design system, Data visualisation interaction**
  https://warp-ds.github.io/docs/foundations/data-visualization/interaction (secondary: search snippet)
  Point used: pointer-accessible information must also be available by keyboard; interactive elements need visible focus outlines; highlight on hover and focus with dimming of other elements.

- **S23. Deque, How to make interactive charts accessible**
  https://www.deque.com/blog/how-to-make-interactive-charts-accessible/ (secondary: search snippet)
  Point used: tooltips and data values should be keyboard-navigable and readable by screen readers, alongside a chart summary.

## 12. Source conflicts and gaps

Conflicts, and the position this skill takes:

- **Pie charts.** S9 (Spence and Lewandowsky) found pies comparable to bars for proportions; S24 describes Few as strongly against pies; S19 finds bars more precise for ranking. Position: bars by default; pies only for two or three clearly different slices with labelled values.
- **Truncated axes.** S10 finds that truncation distorts perception even when signalled, and advises judging by the scale of the meaningful effect; practice (S12, S15) requires bars at zero. Position: bars at zero always; lines may use a labelled, honest range.
- **Minimal versus embellished design.** S17 (Tufte) favours minimalism; S11 and S18 show embellishment can aid memory while minimal charts suit precise value reading. Position: minimal for reading values; embellishment only when it does not hide values.
- **Colour-blind-safe ColorBrewer schemes.** Sources disagree on the count (S11 reports one categorical scheme with up to four colours; a student evaluation in secondary sources reports all sequential schemes pass). Position: check the filter on the site, and do not quote a count.
- **Tooltips.** S21 and S22 treat hover as a limit; S23 adds the need for keyboard and screen reader access to tooltip data. No conflict on the rule; the strictest reading is used.
- **Cleveland and McGill's venue.** A search result labelled the 1984 study as Science; the 1984 paper is in JASA and the Science-labelled file is the 1986 IJMMS paper. Position: cite both correctly, as above.

Gaps and what could not be verified:

- Few's books and the 2007 PDF text were not readable in this research; Few-attributed points are secondary.
- The Okabe-Ito hex values come from secondary sites; the primary page shows them as an image.
- The Cleveland and McGill 1984 and Harrower and Brewer 2003 texts were not opened; their points come from search summaries.
- The Datawrapper zero-baseline article body and number-format article were not read.
- The sorting rule (order categories by value) is common practice; the one secondary source found for it returned 404 at check time and was dropped.
- The SAGE 2024 study (S19) and WorldCat record (S9) returned HTTP 403 to automated checks; their points come from search summaries.
- The GOV.UK service manual chart page returned HTTP 404 and was not used.
- Tufte's book and Bateman et al. (2010) were not opened directly.
- Tool names in these references (Viz Palette, Sim Daltonism, Color Oracle) were not tested in this environment; `scripts/contrast_check.py` was tested.
