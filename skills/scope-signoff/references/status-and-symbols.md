# Status, colour and symbols

Read this before writing any status, colour, legend or symbol in the document, the doc copy or a deck. Both outputs use this one table, so a client never sees two words or two colours for one state.

## Contents

1. Project and step status
2. Wave outcomes on the timeline
3. Symbols
4. Colours and the theme
5. Legends

## 1. Project and step status

One word per state, the same in the document's status column, the deck's pills and the email.

| Status | Means | Evidence needed | Colour | Pill |
| --- | --- | --- | --- | --- |
| Works today | Built and in use; nothing open | Someone saw it run: a demo, a run log, or a named person confirmed | green | solid green |
| For sign-off | Built as the client asked; waiting for their sign-off | Someone saw it run (name who and when), and the client has seen it and has not yet signed | green | green outline, dashed |
| Finishing | Some steps work, named steps still open (the project is not yet agreed as a whole; its steps at For sign-off or Works today are agreed) | The open steps by ID | amber | solid amber |
| Gathering context | No agreed scope yet and no built step (a project with any built step is Finishing, even if never agreed); a workshop or more information comes first | The next meeting or question | red | solid red |
| Changes requested | The client returned it with a No or a comment | The returned rows by ID | amber | amber outline |

Rules:

- Words from other trackers map on: "in progress" and "blocked" are Finishing; "done" is Works today only with the evidence above. A step blocked on something the client supplies stays in scope as Finishing, names the ask ("waiting on A1"), and its done-when starts the clock from that input.

- Order, least to most finished: Gathering context, Changes requested, Finishing, For sign-off, Works today. A returned No therefore always shows on the project pill; a scope change the person relays after signature shows Changes requested on its project until the new wording is agreed. Steps use the same words. A project's status is its least-finished step's status. A step not started counts as Gathering context only when the project has no built step; otherwise the project is Finishing and the step shows the pill Finishing with its ID named as open. A step built but not yet seen running is Finishing.
- Project statuses (this table) and wave outcomes (section 2) are two separate colour sets with separate legends. Red is Gathering context on a pill and First build on a wave bar; the legend on each slide says which.
- A project with some steps built and some not started or blocked is Finishing, not Gathering context: Gathering context means no agreed scope yet. A project that is built but not agreed is For sign-off only when the client has seen it; otherwise it is Finishing.
- "Mostly built" in notes is Finishing, never Works today. If no source names the open steps, ask the person to name them (or point to the ticket list) as a decision; never invent them.
- Synonyms map to the table: "information gathering" is Gathering context; "mostly works today" is Finishing. In a restyle the signed words stay as they stand (list the synonyms in the hand-over; the mapping applies to a refresh or new pack); statuses are carried from the signed file (`known (source: signed file)`); evidence is not reopened.
- An approved older deck's own words never override this table: RED, YELLOW and LIGHT GREEN are colours, not statuses. Map each to a status word and record the mapping as a ledger line.
- A status you inferred is a ledger line marked `proposed`; confirm it before the pack leaves.
- A Gathering context project is red everywhere except the overview's progress bar, which it does not have (deck-pattern.md section 1): its pill, accent chips and headings on its own slide are red. Its "Our understanding, not scope" badge stays amber, because it is a caution, not a status.

- **Signed is not a status.** After signature the status column keeps the build status (a signed For sign-off row keeps those words; the "has not yet signed" test in the table applies before signature only); the signature table and version label record that it is signed. In a document, a status word shows the pill's colour as text colour or cell shading, with the word kept.
- **Later phase is a label, not a status.** A project whose scope is agreed but moves out of this sign-off is shown with a grey outline label "Later phase" (never Gathering context, which means no agreed scope), has no progress bar, no confirm table and no workshop section, and appears in What changed as moved. Its wave bar, if any, is Planned. The client signs nothing for it in this round (it stays outside the sign-off wording until its own sign-off), and the overview and the cover email show the Later phase label where a status pill would sit.

## 2. Wave outcomes on the timeline

Wave bars show what happened in a period, not the current status, so they have their own short legend.

| Wave outcome | Colour | Style |
| --- | --- | --- |
| First build | red | solid |
| Gaps found | amber | solid |
| Built as expected | green | solid |
| Refining | green | 45% opacity |
| Planned | grey | outline |

A timeline that mixes past dated waves with rule-based future ones uses one dated axis with a today line (the dated rule wins), and the rule-based waves start at the today line; an axis of only rule-based waves, or a brief that says "no calendar dates", uses the sequence axis (deck-pattern.md). Each bar carries its outcome word as its label (or the rule, for a Planned bar), so colour is never the only cue. A bar that starts on a rule (after approval, after access) is drawn as Planned from the axis start (week 0 on a rule-based axis; on a dated axis, including one that mixes past waves with rule-based ones, from the today line) with its rule as the label, never at a made-up date. On a rule-based axis (week 0 = sign-off) there is no today line; the axis label says the clock starts at sign-off.

## 3. Symbols

| Symbol | Means | Where |
| --- | --- | --- |
| Diamond | A milestone: dated on a dated axis, an undated event on a sequence axis | Timeline axis and rows |
| Star or asterisk on a milestone | Has a footnote below the timeline | Timeline |
| Dashed outline | Built, not yet signed off | Pills |
| Today line | The build date of the pack | Timeline, when any date is in the past |
| Bold italic | A decision or an input needed from the client | Document |
| Tick box | A line the client answers | Doc copy checklists |

Use line icons from the template or one consistent icon set. Never emoji. Every symbol used appears in a legend.

## 4. Colours and the theme

Take colours from the template's theme slots, not hard-coded values, so a restyle carries them, except the status colours: green, amber, red and grey keep the fixed meanings of section 1 whatever the theme maps. If the template gives none, or a reference theme maps its slots differently, map by role and check each by eye:

| Role | Theme slot | Neutral default (replace with the house palette, except the three status rows (accent 2 green, accent 5 red, accent 6 amber) and the grey of the Planned and Later phase labels, which keep their hex values in every template; a theme that clashes with them is asked, not applied) |
| --- | --- | --- |
| Primary, milestones, key numbers | accent 1 | blue `#125DE8` |
| Works today, built | accent 2 | green `#199367` |
| Gathering context, first build | accent 5 | red `#C8473F` |
| Finishing, gaps, cautions | accent 6 | amber `#D49A12` |
| Card and row backing | background 2 | pale blue `#EFF3F9` |
| Text | text 1 and 2 | dark navy |
| Muted text, Planned bar outline | fixed | grey `#5A667A` |

Never rely on colour alone: the status word is always written in or beside the pill. Precedence is as in SKILL.md (person, house rules, template theme, these defaults); if the person asks for a colour change, record it as a decision and update this mapping for the whole pack, not one shape.

## 5. Legends

- **Overview slide:** one line under the rows: status pills used, and what dashed means.
- **Timeline slide:** wave outcome colours used, diamond, star footnotes, today line if drawn.
- **Document:** the "How to read" paragraph says what the status words mean in one sentence each, and what bold italic marks.
- Show only the entries actually used on that slide or page.
