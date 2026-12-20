# Deck pattern

Read this when building, restyling or refreshing the wave deck.

## Contents

1. Slides
2. Colour and status definitions
3. Timeline geometry
4. Building it
5. Checks

## 1. Slides

Two fixed slides (overview, timeline), then one slide per project (a title slide from a template or reference deck stays only if the person keeps it; a personal-update slide is dropped unless the person asks for it), so three projects make five and one project makes three, unless the person names a shorter set (decision-interview.md section 3). A deck may leave out steps and questions (the document is the full list), but every step, question or ask a slide shows carries its ID. A Later phase project has no slide of its own: it appears on the overview with its label. Titles are at least 24 pt and legends at least 11 pt unless the template sets its own. Projects merged onto a shared slide each keep their status pill, their asks and their IDs. If the person asks for fewer slides, or says "keep it tight" with more than three projects, ask in the first grilling round for a slide count and which to merge (for example the smaller projects onto one slide, or onto the overview); six or seven slides is fine if the person says so. A title slide is added only if the template or the person's reference deck has one and the person keeps it:

1. **Overview.** One row per project: code, name, a progress bar (steps at Works today or For sign-off over total steps; a Gathering context project has no bar, only the label "scope not yet agreed"), a status pill, the next step. A legend line says what dashed means. A strip on the right or bottom holds "What we need from <client>".
2. **Wave timeline.** Date axis across the top with milestone diamonds. One row per project. Each row has bars for waves. Footnotes explain starred milestones. A control strip along the bottom lists what the client stays in control of (read only, staff approve, confirmed costs, client's own accounts).
3. onwards. **One slide per project.** The title states the project and its status in plain words ("Investor Scouting: two steps to finish"), never a label alone. Lead sentence: one line saying where the project stands and what the client is asked to do; three or four cards of what the client gets (defaults, unless the template or the person sets others: body text at least 14 pt, at most about 40 words a card, at most four cards), the open question or decision, and the single action needed from the client. A project still gathering context says "Our understanding, not scope" and shows, in the document's own wording and instead of cards, the understanding paragraph, the three workshop questions and the workshop-date question.

No speaker notes unless asked: existing notes are read for sensitive content, then dropped, kept or rewritten as the person chose. No tab bar from other decks. A section label replaces any top navigation. Footer: supplier name and "Commercial in confidence" in a new deck; in a restyle of a signed deck the signed footer text moves into the template's footer slot. You never add a personal-update or internal title slide yourself (one the person asks to keep stays); a title slide from a template or reference deck stays only if the person keeps it. A tab bar or navigation in a reference file's masters or layouts is removed.

**Two decks.** If the pack has two decks (for example a wave deck and an older status deck), the person decides which is the source. The other gets the same counts, IDs, status words and asks for whatever it shows, even if its layout differs. Run `pack_check.py` across both. In a restyle, ask whether the old deck is also refreshed to match (record the first mode that applies, SKILL.md) or left as it is; the brief's `outputs` field records the answer.

## 2. Colour and status definitions

Status words, pill styles, wave outcome colours, symbols, theme slots and legends are all in [status-and-symbols.md](status-and-symbols.md). Use only those, and show a legend for every symbol a slide uses.

## 3. Timeline geometry

Pick the first and last date, then set pixels per day from the width: `x = x0 + (date - first) * width / days`. Tick the weeks plus the last date. Place diamonds at the same function. Row height about 0.8 in, bar height 0.34 in, bar label 11 pt bold. A right-edge milestone label aligns right so it stays on the slide.

**No calendar dates.** If the brief says "no calendar dates", the timeline uses a sequence axis: waves in order, then rule-based waves from week 0 = sign-off. Diamonds mark events (sign-off, access in place, workshop) with no date labels. Version and signature dates on documents are not milestones and stay. One calendar date given by the client (a sign date) with rule-based waves after it puts the date on the axis as the start and uses the rule-based layout from it. Past waves kept as history may keep their dates, marked "(history)", beside the sequence axis.

Today's date matters. If the last date is in the past, ask (round 1) whether to extend the axis to show what comes next (not in a restyle of a signed deck), label the slide as history, or switch to rule-based waves. The axis type follows status-and-symbols.md section 2 (dated axis, or weeks from the start condition, "week 0 = sign-off", labelled so); never invent calendar dates. Draw a today line on a dated axis when any milestone is past.

## 4. Building it

**Refresh (a deck the client has not seen).** Save a dated copy, then edit the person's deck in place (for a restyle of an unsigned deck use the Restyle build below with the draft as the content source; a deck the client has seen is frozen: build v2 as a new file, revisions.md section 1): replace paragraph text by setting the first run and clearing the others so run styling survives; if a paragraph mixes styles, edit only the run that changes. To recolour a shape, rewrite its fill's scheme colour; to copy a pill, copy its shape properties by name, not by position.

**Restyle.** The style source is the reference file; the content source is the old deck. Copy the reference file, delete its slides' content (keep masters, layouts, theme, fonts, icons), and rebuild the content. "Keep the diagrams" means keep each diagram's structure, data, dates and labels; its shapes are redrawn in the new theme. If the reference belongs to another client or project, nothing of its text, names, logos, notes, footer or properties may remain: search for its names after the build (`pack_check.py --never`) and look for its logo in the render.

**New deck, no deck to copy.** Start from the supplier's own template if the house rules name one; otherwise build from a blank presentation with the neutral palette in status-and-symbols.md. If the person likes another client's deck, use it as a layout reference only and follow the Restyle rules above for stripping it.

**Both.** Remove stale animation timing from a slide you rebuild, or the file fails validation. Name the output with SKILL.md's file-name rule; if the person typed a name with a colon or slash, propose the nearest safe name in round 1.

## 5. Checks

Validate the file (for example the pptx skill's validator against the original), render to images (LibreOffice to PDF, then PDF to PNG), and look at every slide: overflow, overlaps, legends, colours by meaning. Run `pack_check.py` with the document first. If the renderer substitutes a font the theme names, say so in the hand-over so the person does not judge the layout from a wrong font.
