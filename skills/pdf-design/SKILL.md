---
name: pdf-design
description: "Use only to design and check the final look of a PDF deliverable that will be printed or sent to a senior or external reader: executive or strategy papers, board and decision briefs, option papers, proposals and client documents. Provides an answer-first strategy-paper standard, a token-driven component library (covers, KPI tiles, callouts, score bars, comparison grids, 2x2 maps, control loops, ladders, UI mocks, layered stacks, source tables), hard production rules, and a render script that prints with headless Chrome and checks font embedding, the 8 pt text floor, footer clearance and margins. Not for extracting, merging, splitting, filling or converting existing PDFs (use the pdf skill), not for slide decks (.pptx) or spreadsheets (.xlsx), and not for web pages that are not meant to print."
---

# PDF design

This skill produces PDFs that read as finished, senior documents: answer-first pages, numbers as the focal point, diagrams drawn at print size, and one disciplined palette. The reference is `templates/strategy-paper.html` (15 pages). Each rule below prevents a defect seen in earlier outputs: flat tables, small cramped type and a generic report look.

## When to use

- An executive or strategy paper, board or decision brief, option paper, proposal, report, scorecard, client document or reference book.
- The reader is senior or external, and the PDF must look professional without a designer.

Not for slide decks (use a slides skill), spreadsheets (use a spreadsheet skill), or a web page that is not meant to print.

## 1. Workflow

1. **Write the reader's decision in one sentence.** If you cannot, the document is not ready.
2. **Confirm the audience, palette and font.** The audience sets the evidence bar. Replace the placeholder palette with your own before drafting.
3. **Plan pages as findings.** One idea per page. Write each page's answer-first title before any layout. Read the titles in order: they should tell the whole story.
4. **Gather sources and tag every figure** VERIFIED, VENDOR CLAIM or ASSUMPTION (section 4).
5. **Copy the templates** to a working folder outside any code repository, then build from the closest template using the components in `references/components.md`.
6. **Render and check** with `build/render.py` until every check passes, then read the contact sheet and each page PNG (section 6).
7. **Run the checklist** (section 8). Offer the HTML companion only where interaction adds meaning (section 7).

## 2. Design principles, with reasons

1. **One idea per page.** *Reason:* a reader can find, quote and cite a page. Two ideas on one page halve the impact of both.
2. **Answer-first titles that state the finding.** "The platform scores 13 of 40", not "Scorecard". The kicker above names the section; the lede below qualifies. *Reason:* readers scan titles and stop, so the titles alone must carry the argument.
3. **Numbers are the focal point.** A number that matters is set large (KPI 28 pt, card numeral 18 pt) with its label and evidence tag, not buried in prose. *Reason:* the eye lands on the largest, darkest mark first; make that mark the proof.
4. **One focal element per page,** and a rhythm of weights: one dark block, some light panels, white space. *Reason:* pages of only tables or only cards read as flat and generic.
5. **Diagram before table.** Show the shape (score bars, map, loop, ladder), then give the detail in a table. *Reason:* a picture is grasped in seconds; a table is the evidence behind it.
6. **Generous, readable type.** Body 9.4 pt with line height 1.5, lede about 11 pt, title 21 pt extra bold (the shipped Arial scale; re-check after changing the face). 8 pt is the floor, not the default. *Reason:* small, cramped type was the main complaint about earlier outputs.
7. **Colour carries meaning.** The dark role colour (`--brand-dark`) is for structure, the accent for navigation and data, and the gap colour only for gaps and risks. Every colour meaning is also stated in words. *Reason:* when the gap colour always means "gap", the reader learns it in one page, and greyscale readers still get the words.
8. **Avoid the generic AI look.** No accent rail on every card (the gradient tab marks one row of peer cards at most), no emoji or decorative icons, no purple or rainbow gradients, no centred-everything layouts, no stock imagery, no adjectives where a number fits. *Reason:* these are the marks of a template, and senior readers discount a document that looks templated.
9. **Evidence, not adjectives.** Replace "strong" or "seamless" with the measured result and its condition. *Reason:* a number survives scrutiny; an adjective invites doubt.
10. **Keep blocks whole and pages full but not crammed.** Aim for 80 to 90 percent of the page; no near-empty pages, no split tables or diagrams. *Reason:* fixed pages make this visible and fixable before delivery.

## 3. Hard production rules

These were learned by shipping broken PDFs. Do not relax them.

1. **Fixed-size page sections.** Each page is `<section class="page">`: 210 x 297 mm, `@page { size: A4; margin: 0 }`, `overflow: hidden`, with the running header (`.rh`) and footer (`.rf`) inside the section. *Reason:* covers and mastheads can bleed, every page is a controlled canvas, and overflow is clipped and caught by the checks instead of spilling onto a stray page. Do not rely on Chrome's flowing pagination or margin boxes.
2. **SVG at print scale.** A full-width diagram uses `viewBox="0 0 493 H"` (174 mm content width = 493 pt) with `width="100%"`, so 1 unit = 1 pt and `font-size` is the printed size. Inside one `.two` column use width 238. **Never scale a wide viewBox down:** a 700-unit drawing squeezed to 493 pt prints 8 pt labels at 5.6 pt. Redraw instead.
3. **8 pt minimum for every text run,** including tags, pills, table headers, footers and diagram labels.
4. **Embedded fonts.** The default face is Arial, a system font that embeds automatically. To use another face, put its files in a `fonts/` folder you create beside the HTML (only if your licence allows embedding; no font files ship with this skill), declare them with `@font-face` in `components.css`, and set `--font`. Print with the Chrome flags `--allow-file-access-from-files --virtual-time-budget=8000 --no-pdf-header-footer` so local fonts load before printing and Chrome adds no header (`render.py` does this). Confirm with PyMuPDF `get_fonts()`: every face is embedded and no fallback family appears. Pass `--fonts "Your Font"` to make the check name the expected family.
5. **Automated checks after every render** (`build/render.py`): viewBox widths, page count and A4 size, fonts embedded, no text under 8 pt, lowest body text above the footer zone, nothing past the side margins (text, vector shapes, and a raster scan of the margin strips). *Reason:* a market grid once overflowed the right margin after pill sizes grew, and a KPI tag was clipped by its tile; both looked fine at a glance and both were caught by these checks.
6. **Tokens only.** Pages and SVGs use `var(--token)`, never hex values. Change the palette in one place: the `:root` block of `components.css`. *Reason:* one change restyles everything, and colours cannot drift between pages.
7. **Fixed-layout grids.** Dense comparison tables use `table.grid` with explicit column widths. *Reason:* a long pill otherwise widens the table past the margin.
8. **Footer on every page except the cover:** prepared date and classification left, "Page x of y" right, written into each page.

## 4. Evidence rules

- Every figure, table and diagram carries a source line (`.src`) and an evidence tag:
  - **VERIFIED**: read in an authorised source or in the code, with the date.
  - **VENDOR CLAIM**: stated by a supplier or in supplier-sourced coverage; not tested by you.
  - **ASSUMPTION**: judgement, illustration or planning value; give an owner or "for discussion".
- **Scores are "evidence verified, score is judgement".** Say so in the source line of any scorecard. *Reason:* the facts are checked, but a rating is opinion against a rubric, and readers must be able to challenge it.
- Rate competitors on public material and say that this favours them. Say "we recommend" for a recommendation.
- Mock-ups and rosters are labelled illustrative. Facts, capabilities, prices and commitments come from authorised sources. If you cannot verify one, tag it ASSUMPTION or leave it out.

## 5. Conventions

1. **Spelling and dashes.** The templates default to Australian English (`lang="en-AU"`); change this to your organisation's convention. Avoid em dashes in prose.
2. **Palette and font.** One typeface per document. Replace the placeholder palette with your own, and keep the role names. Logos: use a text wordmark by default, and add a logo file only where you hold the rights to it.
3. **Classification** in the footer: use the classification the requester or the organisation's document standard gives, shown here as `<classification>`. Do not assume a default. Reason: a classification is a policy decision, and a wrong one misleads readers.
4. **No pricing, client or personal data** in the skill or the templates. Put such data in a document only when the requester supplies it and the audience may see it.
5. **No emoji, stock imagery or decorative icons.**
6. **Sample text.** The templates describe a fictional organisation, "Example Co", and show sample figures. Replace all of it. Keep the principles, not the sample wording.

## 6. Production

1. Copy `templates/` (the HTML you need and `components.css`, plus `fonts/` only if you add a font) to a working folder outside any repository.
2. Set the header brand, section names, footer date, classification and page numbers. Delete the components you do not need.
3. Render and check:

   ```
   python3 build/render.py work/paper.html --pages 15 [--out DIR] [--fonts "Font Name"] [-v]
   ```

   Run it from the skill folder, or give the full path to `build/render.py`. It prints `PASS` or `FAIL` for each check, writes `<name>.pdf`, `pNN.png` and `contact.png` (to a `render/` folder beside the HTML unless `--out` is given), and exits non-zero on any failure. `python3 build/render.py --help` lists every option.

   Requirements: Google Chrome (or `CHROME=/path/to/chrome` if it is not in a standard location) and PyMuPDF (`pip install pymupdf`). The script stops with a clear message if either is missing. Nothing is downloaded at run time.

4. Read `contact.png`, then each page PNG. Look for: label collisions in diagrams, a near-empty page, a page with two competing focal points, the gap colour used for anything but a gap, clipped tags or pills, and a title that states a topic instead of a finding.
5. Fix and re-render until every check passes and the pages read well. Make three review rounds at most on one defect; if it persists, change the layout rather than nudging it.

For a two-page brief, start from `templates/brief.html`: a masthead band, a KPI row and a dark callout on page 1, then scored options, notes, next steps and sources on page 2. For a longer paper, start from `templates/strategy-paper.html` and keep its page types: cover, answer, definition, scorecard, market grid, map, operating model, ladder, experience, learning, direction, decisions and sources.

## 7. Output boundary and the interactive companion

A PDF is static: no hover, toggles, filters or live data, and no JavaScript. Anything the reader must see is in the PDF.

Where interaction helps an on-screen reader, build an HTML companion with the same content and order, the same answer-first titles and evidence tags, one data source, theme-aware tokens (light and dark), and interaction only where it adds meaning. Its default view matches the PDF. Keep it private by default and give the requester the link; the PDF remains the record. Details: `references/output-boundary.md`.

## 8. Pre-delivery checklist

- [ ] `render.py` reports PASS on every check, with the expected page count.
- [ ] Page titles, read in order, tell the whole argument. Each states a finding.
- [ ] One idea and one focal element per page. No near-empty page.
- [ ] Numbers that matter are set large, each with an evidence tag.
- [ ] Every figure and table has a source line and a tag. Scorecards say "evidence verified, score is judgement".
- [ ] Every SVG is drawn at print scale (493 or 238 wide) and its labels do not collide.
- [ ] The gap colour appears only on gaps and risks. Gradient tabs appear on one row of cards per page at most.
- [ ] Tokens only: no hex values in the page or its SVGs.
- [ ] Footer on every page after the cover: date, classification, page x of y.
- [ ] Spelling and dashes follow section 5. No emoji, and no placeholder or sample text left.
- [ ] Facts and commitments match authorised sources.

## 9. Governance

This skill sets presentation rules. Facts, commercial terms and product capabilities come from the authorised sources of the organisation using it. Changes to the theme tokens, the default typeface or these rules should be reviewed by the owner of the document standard before they are adopted. Record proposals for review rather than changing the standard in place.

## References

- [references/components.md](references/components.md): read when building a page and you need the markup, rules or limits for a component.
- [references/design-tokens.md](references/design-tokens.md): read when setting the palette, font or type scale, or when a token's role is unclear.
- [references/charts-and-diagrams.md](references/charts-and-diagrams.md): read when choosing a chart type or drawing an SVG chart or diagram.
- [references/visual-analysis.md](references/visual-analysis.md): read when reviewing a render, or when you need to see why the exemplar is built this way.
- [references/output-boundary.md](references/output-boundary.md): read when the reader will also use the document on screen, or when deciding what a PDF can carry.
- `templates/strategy-paper.html`, `templates/brief.html` and `templates/components.css`: the exemplar, the two-page brief and the component library. Read the relevant template before building from it.
- `build/render.py`: prints and checks the document. Run it with `--help` before first use.

## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
