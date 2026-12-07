# Visual analysis: why the exemplar works

Read when you are reviewing a render, deciding whether a page passes, or explaining to someone why the exemplar is built the way it is.

The standard is `templates/strategy-paper.html` (15 pages, A4). Earlier outputs were judged visually poor: flat tables filling whole pages, small cramped type and a generic report look. This file records what the exemplar does differently, so the same choices can be made for any new document.

## 1. Method (repeat for any page you build)

1. Rasterise every page (`build/render.py` writes `pNN.png` and `contact.png`). Read the contact sheet first: the rhythm of dark, light and accent across pages shows at a glance.
2. For each page, answer in writing:
   - **Finding:** can the title be quoted as the answer? Does it contain the number or verdict?
   - **Focal point:** what does the eye land on first? Is it the thing that proves the title?
   - **Weight:** is there one dark or saturated element, or several competing?
   - **Space:** is the page full to about 80 to 90 percent, with air between blocks, and no orphan block at the foot?
   - **Colour meaning:** is every gap-coloured mark a gap or a risk? Is every accent mark structure, not decoration?
3. Fix and re-render. A page passes when a reader can state its finding after five seconds.

## 2. Page by page

The exemplar is a set of page types. Use the same types for your own paper; replace the sample content.

| Page | Idea | Focal point | What makes it work |
|---|---|---|---|
| 1 Cover | The question the paper answers | Large title with the key phrase in the bright accent | Full bleed; two radial glows give depth without imagery; three to four pills preview the structure |
| 2 Answer | The verdict and the ask | Three KPI numbers, then the dark callout | The whole paper on one page; numbers carry the argument; one warning note flags the risk |
| 3 Definition | What the term means | Three-column SVG, the target column outlined in accent | Diagram before table; the comparison is visual, the principles table is the proof |
| 4 The bar | The test applied later | Five-step scale strip | The scale is drawn once and reused on later pages |
| 5 Scorecard | Where we stand | Score bars against a dashed threshold | Distance to the line is visible without reading numbers; zero shows as a gap-coloured stub |
| 6 Review | Strengths and gaps | Paired panels: neutral versus gap-coloured | The keep/fix split is spatial; over-claims are a table with the fix in the last column |
| 7 Market | Competitors on the same terms | Pill grid with your own row highlighted | Pills replace prose; the conservative-rating caveat is in the lede |
| 8 Map | Where you can win | Empty winning corner with your target ring | One arrow carries the strategy; positions tagged ASSUMPTION |
| 9 Model | How the target works | Control loop with gap-coloured human touchpoints | Legend column explains the diagram; table below makes it concrete |
| 10 Ladder | How autonomy is earned | Staircase with the "today" marker | Rising colour mirrors rising autonomy; three cards give the rules |
| 11 Experience | What changes for users | Before and after mock | Shows the change rather than describing it; labelled illustrative |
| 12 Learning | How it improves and flexes | Loop panel plus layered stack | Two small figures, each with its own caption |
| 13 Direction | The three moves | Three numbered cards over a dark band | Moves map to the criteria in a small table |
| 14 Decisions | Commitments and risks | Commitment table | Open questions as cards, so they read as questions, not tasks |
| 15 Sources | Where each statement comes from | Evidence tags in the status column | Evidence key and scope note close the paper |

## 3. Patterns to repeat

- **Rhythm of weights.** Each page mixes one dark block (callout, table head, dark diagram core), one light panel area and white space. Pages of only tables, or only cards, look flat.
- **Numbers as figures.** A number that matters is set large (18 to 40 pt) on its own, not buried in a sentence.
- **Diagrams drawn at print size.** Every SVG is 493 units wide for a 493 pt column, so labels print at 8 to 9 pt and line weights stay crisp.
- **Generous but controlled type.** Body at 9.4 pt in Arial with line height 1.5, lede 11 pt, title 21 pt extra bold. Wide letter-spacing only on 8 pt capitals.
- **Restraint with accent.** The gradient appears as thin marks (KPI top, footer bar, card tab), never as a large fill behind text.
- **Gap colour means a gap.** Zero scores, "today" markers, risks and over-claims. Nothing else uses it.

## 4. Defects found and fixed

These came up while the exemplar was built. They are the checks to keep.

- A KPI tag was clipped by its tile edge because the tag text was too long. The render check found it as a shape past the margin. Fix: shorter tag text.
- A market grid overflowed the right margin after pill sizes grew. Fix: `table.grid` with fixed layout and explicit column widths, plus the margin check.
- Links printed in the default link colour. Fix: `a { color: inherit }` in the component CSS.
