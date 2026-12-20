# Deck pattern

Read this when building, restyling or refreshing the wave deck.

## Contents

1. Slides
2. Colour and status definitions
3. Timeline geometry
4. Building it
5. Checks

## 1. Slides

Five slides, nothing more:

1. **Overview.** One row per project: code, name, a progress bar, a status pill, the next step. A legend line says what dashed means. A strip on the right or bottom holds "What we need from <client>".
2. **Wave timeline.** Date axis across the top with milestone diamonds. One row per project. Each row has bars for waves. Footnotes explain starred milestones. A control strip along the bottom lists what the client stays in control of (read only, staff approve, confirmed costs, client's own accounts).
3. to 5. **One slide per project.** Lead sentence, three or four cards of what the client gets, the open question or decision, and the single action needed from the client. A project still gathering context says "Our understanding, not scope" and shows its workflow in plain words.

No speaker notes unless asked. No tab bar from other decks. A section label replaces any top navigation. Footer: supplier name and "Commercial in confidence".

## 2. Colour and status definitions

Take colours from the template's own theme, not hard-coded values. Defaults, if the theme gives none:

| Role | Theme slot | Default | Meaning |
| --- | --- | --- | --- |
| Primary, milestones | accent 1 | blue `#125DE8` | Milestone diamonds, links, key numbers |
| Built, accepted | accent 2 | green `#199367` | Works today, client accepted |
| Not started, gathering | accent 5 | red `#C8473F` | First build, information gathering, no scope yet |
| Gaps, finishing | accent 6 | amber `#D49A12` | Gaps found, steps still to finish |
| Row and card backing | background 2 | pale blue `#EFF3F9` | Cards, rows |
| Text | text 1 / text 2 | dark navy | Body and headings |
| Muted text | fixed grey | `#5A667A` | Leads, footnotes, row status lines |

Wave bars: First build red, Gaps amber, Built as expected green, Refining green at 45% opacity. A dashed outline means built but not yet signed off. A project that is gathering context is red on every slide, in the bar, the pill and the accent chips, and the amber badge "Our understanding, not scope" stays amber. Use line icons, never emoji.

## 3. Timeline geometry

Pick the first and last date, then set pixels per day from the width: `x = x0 + (date - first) * width / days`. Tick the weeks plus the last date. Place diamonds at the same function. Row height about 0.8 in, bar height 0.34 in, bar label 11 pt bold. A right-edge milestone label aligns right so it stays on the slide.

## 4. Building it

Copy the person's own deck, drop the slides you do not need, and edit what remains. That keeps theme, fonts, icons and footer. Replace paragraph text by setting the first run and clearing the others so run styling survives. To recolour a shape, rewrite its fill's scheme colour; to copy a pill, copy its shape properties by name, not by position. Remove stale animation timing from a slide you rebuild, or the file fails validation.

## 5. Checks

Validate the file against the original, render to images, and look at every slide. Search the text for banned words, stray double punctuation and missing question marks. Check each count word against the document.
