# Component library

Read when you are building a page and need the markup, rules or limits for a component.

## Contents

- [How to use this file](#how-to-use-this-file)
- [Global rules](#global-rules)
- [1. Full-bleed cover](#1-full-bleed-cover-with-radial-glow)
- [2. Running header and footer](#2-running-header-and-footer)
- [3. Kicker, answer-first title and lede](#3-kicker-answer-first-title-and-lede)
- [4. KPI tiles with evidence tag](#4-kpi-tiles-with-evidence-tag)
- [5. Dark decision callout](#5-dark-decision-callout)
- [6. Tinted and warning notes](#6-tinted-note-and-warning-note)
- [7. Card grids](#7-card-grids-2-3-4)
- [8. Score bars against a threshold](#8-score-bars-against-a-threshold-line)
- [9. Comparison grid with status pills](#9-comparison-grid-with-status-pills)
- [10. 2x2 positioning map](#10-2x2-positioning-map)
- [11. Control-loop diagram](#11-control-loop-diagram)
- [12. Staircase (ladder) diagram](#12-staircase-ladder-diagram)
- [13. Before and after UI mock](#13-before-and-after-ui-mock)
- [14. Layered stack diagram](#14-layered-stack-diagram)
- [15. Sources table with evidence tags](#15-sources-table-with-evidence-tags)
- [16. Small parts](#16-small-parts)

## How to use this file

Every component lives in `templates/components.css` and reads tokens only (see `design-tokens.md`). Never put a hex value in a page. Each entry gives the purpose, the rules and a snippet. A working example of each is in `templates/strategy-paper.html` (page numbers given) or `templates/brief.html`. The sample wording in the snippets is placeholder text: replace it.

## Global rules

- Text runs are 8 pt or larger, including tags, table headers and diagram labels.
- The gap colour (`--gap`, `--gap-ink`, `--gap-tint`) marks gaps and risks only.
- One focal element per page: a callout, a KPI row, a diagram or a highlighted row. Not all of them.
- Accent marks are rationed: the gradient tab (`.card.top`) is for one row of peer cards, not every card in the document. No left rails on cards; the left rule belongs to notes only.

## 1. Full-bleed cover with radial glow

Page 1 of a paper. The only page with full-bleed colour, so the reader knows where the document starts. Two radial glows, one large top right and one small bottom left. The title runs to two lines, with the key phrase in a `span` (accent colour). The meta line at the foot replaces the footer. Template: `strategy-paper.html`, page 1.

```html
<section class="page cover">
  <div class="glow1"></div><div class="glow2"></div>
  <div class="inner">
    <span class="wordmark">Example Co</span>
    <div class="eyebrow">Executive strategy paper</div>
    <h1>From manual work<br>to <span>governed operations</span></h1>
    <div class="sub">One sentence on what the paper answers.</div>
    <div class="stripe"></div>
    <div class="pill3"><div>Part one</div><div>Part two</div><div>Part three</div></div>
    <div class="meta"><span>Example Co</span><span>Prepared [date] · Commercial in Confidence</span></div>
  </div>
</section>
```

For a two-page brief with no cover, use the masthead: a 74 mm bleed band at the top of page 1 (`brief.html`).

```html
<section class="page has-masthead">
  <div class="masthead"><div class="glow"></div><div class="inner">
    <div class="top"><span class="wordmark">[Organisation]</span><span>Decision brief · Commercial in Confidence</span></div>
    <div class="eyebrow">Decision brief · Topic</div>
    <h1>Answer-first title</h1><p class="sub">What this decides, who decides, by when.</p>
  </div></div>
  ...
</section>
```

## 2. Running header and footer

Every page after the cover. Placed inside the fixed-size section, so they never drift and Chrome's own header is not used. Header: brand left, section name right in accent capitals, hairline below. Footer: short gradient bar, prepared date and classification left, "Page x of y" right. Write the page numbers by hand; the render check matches `Page \d+ of \d+` and `Prepared` as footer text.

```html
<div class="rh"><div class="brand">Example Co · Paper title</div><div class="sec">3 · Where we stand</div></div>
...
<div class="rf"><div class="bar"></div><span>Prepared [date] · Commercial in Confidence</span><span>Page 5 of 15</span></div>
```

## 3. Kicker, answer-first title and lede

Top of every inner page. The kicker gives the section number and topic. The title states the finding as a sentence a reader could quote ("The platform scores 13 of 40"), never the topic ("Scorecard"). The lede adds one or two sentences of qualification. Keep the title to two lines at 21 pt.

```html
<p class="kicker">3 · Where the platform stands</p>
<h1>The platform scores 13 of 40: assisted order intake with strong controls</h1>
<p class="lede">No criterion reaches the readiness line. Proactivity is absent.</p>
```

## 4. KPI tiles with evidence tag

When two to four numbers carry the page. The number is the focal point: 28 pt extra bold, unit in `small`. The label sits above in accent capitals, one line of meaning below, and the evidence tag last. Keep tag text short enough to fit the tile (the render check flags a clipped tag as a shape past the margin). Use `.n.gap` only for a number that is a gap. Template: `strategy-paper.html`, page 2.

```html
<div class="kpis">                       <!-- .kpis.k2 or .kpis.k4 for two or four -->
  <div class="kpi"><div class="l">Readiness score</div><div class="n">13<small> / 40</small></div>
    <div class="d">Ten criteria scored 0 to 4 from a code review.</div><span class="tag v">Verified · review [date]</span></div>
  <div class="kpi"><div class="l">Event-driven automations</div><div class="n gap">0</div>
    <div class="d">Nothing runs on a business event or a schedule.</div><span class="tag v">Verified · review [date]</span></div>
</div>
```

## 5. Dark decision callout

The one block a decision-maker must read: what we ask them to commit to. Brand-dark fill with a soft glow in the corner, label in bright accent capitals, a short ordered list with bold lead-ins. Once per document, usually on the answer page.

```html
<div class="callout">
  <div class="lbl">What we ask decision-makers to commit to</div>
  <ol>
    <li><strong>The standard.</strong> The definition and the ten criteria become the test.</li>
    <li><strong>The direction.</strong> The three moves take priority over new features.</li>
  </ol>
</div>
```

Dark band (one line that underpins a row of cards, page 13):

```html
<div class="band"><b>Foundation for all three</b><span>Evaluation on real work · cost ceilings · identity for automated actors</span></div>
```

## 6. Tinted note and warning note

A short aside the reader should not miss: a pattern, a reason, a caveat. The tinted note gives context; the warning note (gap colour) flags a gap, risk or over-claim. Use at most one of each per page.

```html
<div class="note"><p><strong>Why ten, not one test.</strong> A product can pass a demo on one criterion.</p></div>
<div class="note warn"><p><strong>Marketing gap.</strong> The claim is ahead of the architecture. Flagged for review.</p></div>
```

With a heading, side by side (page 5): `<div class="two"><div class="note flush"><h3>What is live</h3><p>...</p></div><div class="note warn flush">...</div></div>`.

## 7. Card grids (2, 3, 4)

Parallel findings, options or building blocks. `.card` is outlined; `.card.fill` is a neutral panel; `.card.fill.gap` is the gap-coloured counterpart for "holding us back". `.card.top` adds the short gradient tab: use it on one row per page at most. `.num` gives a large accent numeral for numbered items. Card text is `.small` (8 pt).

```html
<div class="cards c2">                    <!-- c3, c4 -->
  <div class="card top"><h3>Strong controls, thin automation</h3><p class="small flush">Two sentences of evidence.</p></div>
  <div class="card top"><h3>Automation is a layer, not yet the architecture</h3><p class="small flush">Two sentences of evidence.</p></div>
</div>
<div class="cards c4">
  <div class="card fill"><div class="num">1</div><h3>Attention feed</h3><p class="small flush">One sentence.</p></div>
</div>
<div class="cards c2">
  <div class="card fill"><h3 class="accent">Ahead of the market</h3><ul class="list small ink"><li>Point</li></ul></div>
  <div class="card fill gap"><h3 class="gap">Holding us back</h3><ul class="list small ink"><li>Point</li></ul></div>
</div>
```

## 8. Score bars against a threshold line

A scored table where the question is "how far from the bar". Bar width is score divided by the maximum. The dashed line marks the pass threshold (`--threshold`, default 75 percent, which is 3 of 4). A zero score shows as a short gap-coloured stub. Put the score in its own column and state the total in a highlighted last row. Template: `strategy-paper.html`, page 5.

```html
<table>
  <thead><tr><th style="width:24%">Criterion</th><th style="width:9%">Score</th><th style="width:22%">Against the line (3)</th><th>Evidence in the code</th></tr></thead>
  <tbody>
    <tr><td class="lab">1 · Data model</td><td class="score">1</td><td><div class="scorebar"><i style="width:25%"></i><b></b></div></td><td>Evidence sentence.</td></tr>
    <tr><td class="lab">8 · Proactivity</td><td class="score gap">0</td><td><div class="scorebar zero"><i></i><b></b></div></td><td>Evidence sentence.</td></tr>
    <tr class="hl"><td class="lab">Total</td><td class="score">13</td><td colspan="2"><strong>Of 40.</strong> The line is 30.</td></tr>
  </tbody>
</table>
<p class="src">Evidence is read from code; the scores are judgement against the rubric. <span class="tag v">Verified · code</span></p>
```

Change the threshold for another scale: `<div class="scorebar" style="--threshold:60%">`.

## 9. Comparison grid with status pills

Several products or options across several criteria. `table.grid` uses fixed layout so a long pill cannot push the table past the margin; set every column width, totalling 100 percent. Pills classify a cell (Claimed, Not visible, Partial, Deep); they are not evidence tags. Put the evidence status once in the source line. Highlight your own row with `tr.hl`. Template: `strategy-paper.html`, page 7.

```html
<table class="grid">
  <thead><tr><th style="width:15%">Product</th><th style="width:14%">Event model</th><th style="width:15%">Agent work</th><th style="width:56%">...</th></tr></thead>
  <tbody>
    <tr><td class="lab">Product C<br><span class="small" style="font-weight:500">Incumbent</span></td>
      <td><span class="pill p-claim">Claimed</span></td><td><span class="pill p-claim">Claimed</span><br><span class="small">Add-on modules</span></td>...</tr>
    <tr><td class="lab">Product F</td><td><span class="pill p-none">Not visible</span></td><td><span class="pill p-part">Generic</span></td>...</tr>
    <tr class="hl"><td class="lab">Example Co platform</td><td><strong>1</strong> / 4</td><td><span class="pill p-deep">Deep, live</span></td>...</tr>
  </tbody>
</table>
<p class="src">Competitor cells are <span class="tag c">Vendor claim</span>; our cells are <span class="tag v">Verified · code</span>.</p>
```

## 10. 2x2 positioning map

Where products sit on two axes that matter, and the empty corner you target. Neutral grey dots for others, the gap colour for you today, a dashed bright-accent ring for the target, one curved arrow between them. The winning quadrant gets a light gradient wash and a label. Tag it ASSUMPTION: positions are judgement. Template: `strategy-paper.html`, page 8.

```html
<svg viewBox="0 0 493 300" width="100%" role="img" aria-label="Products by domain depth and architecture">
  <defs>
    <linearGradient id="mapWash" x1="0" y1="1" x2="1" y2="0"><stop offset="0" stop-color="var(--accent-bright)" stop-opacity=".08"/><stop offset="1" stop-color="var(--accent-bright)" stop-opacity=".28"/></linearGradient>
    <marker id="mapArrow" markerWidth="8" markerHeight="8" refX="6" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="var(--accent-bright)"/></marker>
  </defs>
  <rect x="40" y="10" width="440" height="250" rx="6" fill="var(--mist)"/>
  <rect x="260" y="10" width="220" height="125" rx="6" fill="url(#mapWash)"/>
  <line x1="260" y1="10" x2="260" y2="260" stroke="var(--rule)"/><line x1="40" y1="135" x2="480" y2="135" stroke="var(--rule)"/>
  <text x="470" y="28" font-size="9" font-weight="800" fill="var(--accent)" text-anchor="end">The open position</text>
  <text x="260" y="278" font-size="8.5" font-weight="700" fill="var(--brand-dark)" text-anchor="middle">X axis title</text>
  <text transform="translate(16 135) rotate(-90)" font-size="8.5" font-weight="700" fill="var(--brand-dark)" text-anchor="middle">Y axis title</text>
  <g font-size="8.5" font-weight="700">
    <circle cx="150" cy="150" r="7" fill="var(--muted)"/><text x="161" y="153" fill="var(--brand-dark)">Product C</text>
    <circle cx="420" cy="232" r="9" fill="var(--gap)"/><text x="410" y="236" fill="var(--gap-ink)" text-anchor="end">Us today</text>
    <circle cx="440" cy="62" r="10" fill="none" stroke="var(--accent-bright)" stroke-width="2" stroke-dasharray="3 2"/><text x="426" y="80" fill="var(--primary)" text-anchor="end">Us, target</text>
    <path d="M424 222 C 440 170, 446 120, 441 76" stroke="var(--accent-bright)" stroke-width="2.2" fill="none" marker-end="url(#mapArrow)"/>
  </g>
</svg>
```

## 11. Control-loop diagram

A repeating process with a governed core: numbered nodes on a ring around a dark centre, the human touchpoints in the gap colour, and a legend column on the right that explains each step. The left part is 330 pt wide; the legend starts at x 330. Template: `strategy-paper.html`, page 9.

```html
<svg viewBox="0 0 493 250" width="100%" role="img" aria-label="Seven-step control loop with human touchpoints">
  <defs><linearGradient id="loopG" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="var(--accent-bright)"/><stop offset="1" stop-color="var(--accent)"/></linearGradient></defs>
  <circle cx="170" cy="125" r="92" fill="none" stroke="var(--rule)" stroke-width="10"/>
  <circle cx="170" cy="125" r="92" fill="none" stroke="url(#loopG)" stroke-width="2" stroke-dasharray="4 5"/>
  <circle cx="170" cy="125" r="44" fill="var(--brand-dark)"/>
  <text x="170" y="122" font-size="9" font-weight="800" fill="var(--on-dark)" text-anchor="middle">Governed</text>
  <text x="170" y="134" font-size="9" font-weight="800" fill="var(--accent-bright)" text-anchor="middle">actions</text>
  <g font-size="8.5" font-weight="700" fill="var(--brand-dark)">
    <circle cx="170" cy="33" r="15" fill="var(--paper)" stroke="var(--accent)" stroke-width="1.4"/><text x="170" y="36" text-anchor="middle" font-size="8">1</text><text x="190" y="22">Sense</text>
    <circle cx="210" cy="208" r="15" fill="var(--gap)"/><text x="210" y="211" text-anchor="middle" font-size="8" fill="var(--on-dark)">4</text><text x="230" y="226">Decide</text>
  </g>
  <g font-size="8" fill="var(--ink)">
    <text x="330" y="22" font-weight="800" font-size="9" fill="var(--brand-dark)">What happens at each step</text>
    <text x="330" y="40"><tspan font-weight="700">1 Sense</tspan> orders, emails, events</text>
  </g>
</svg>
```

Node positions for seven steps on a radius of 92 around (170, 125): (170,33) (242,68) (260,146) (210,208) (130,208) (80,146) (98,68).

## 12. Staircase (ladder) diagram

Levels that are earned one at a time. Five rising blocks from neutral to bright accent, with the level number and name inside each block, and a gap-coloured dashed marker for "today". Text on the two lightest blocks is brand-dark; on the darker three it is `--on-dark`. Template: `strategy-paper.html`, page 10.

```html
<svg viewBox="0 0 493 236" width="100%" role="img" aria-label="Five-level autonomy staircase">
  <rect x="0"   y="176" width="92" height="50"  rx="5" fill="var(--block)"/>
  <rect x="100" y="140" width="92" height="86"  rx="5" fill="var(--accent-soft)"/>
  <rect x="200" y="104" width="92" height="122" rx="5" fill="var(--accent)"/>
  <rect x="300" y="68"  width="92" height="158" rx="5" fill="var(--accent-mid)"/>
  <rect x="400" y="32"  width="93" height="194" rx="5" fill="var(--accent-bright)"/>
  <g font-size="8" font-weight="700">
    <text x="10" y="194" font-size="8.5" font-weight="800" fill="var(--brand-dark)">1</text><text x="10" y="208" fill="var(--brand-dark)">Observe</text>
    <text x="210" y="122" font-size="8.5" font-weight="800" fill="var(--on-dark)">3</text><text x="210" y="136" fill="var(--on-dark)">Prepare for approval</text>
  </g>
  <path d="M246 96 L246 20" stroke="var(--gap)" stroke-width="1.4" stroke-dasharray="3 2"/>
  <rect x="186" y="6" width="120" height="16" rx="8" fill="var(--gap)"/>
  <text x="246" y="17" font-size="8" font-weight="700" fill="var(--on-dark)" text-anchor="middle">Today: every write</text>
</svg>
```

## 13. Before and after UI mock

Shows how the experience changes, without pretending to be a product screen. Two columns: "Today" (blank form fields and a side sheet) and the target (an attention feed with proposals, confidence bars and actions). Label it "Illustrative mock-ups, not product screens" with an ASSUMPTION tag. Template: `strategy-paper.html`, page 11.

```html
<div class="two">
  <div><div class="mock-label">Today · forms first</div>
    <div class="mock"><div class="bar"><i></i><i></i><i></i><span>Sales order entry</span></div>
      <div class="body"><div class="fldl">Customer</div><div class="fld"></div><div class="fld"></div></div></div></div>
  <div><div class="mock-label after">Target · attention first</div>
    <div class="mock"><div class="bar"><i></i><i></i><i></i><span>Needs you · 4</span></div>
      <div class="body">
        <div class="feed"><div class="t">3 orders drafted from email</div>1 line needs a price check.<div class="conf"><i style="width:88%"></i></div>
          <div class="acts"><span class="btn-ok">Approve 2</span><span class="btn-ed">Review 1</span></div></div>
        <div class="feed alert"><div class="t">Use-by in 2 days</div>Proposed: sell-down offer.<div class="acts"><span class="btn-ok">Send</span></div></div>
      </div></div></div>
</div>
<p class="src">Illustrative mock-ups, not product screens. <span class="tag a">Assumption · design direction</span></p>
```

## 14. Layered stack diagram

Architecture or inheritance layers. Full-width bars, each indented 20 pt more than the one above: dark at the top (core) to light at the bottom (live state). The name is extra bold at x + 12, and the description starts at a fixed x. Template: `strategy-paper.html`, page 12.

```html
<svg viewBox="0 0 493 120" width="100%" role="img" aria-label="Four layers from core to live state">
  <g font-size="8.5">
    <rect x="0"  y="0"  width="493" height="26" rx="5" fill="var(--brand-dark)"/><text x="12" y="17" font-weight="800" fill="var(--on-dark)">Platform core</text><text x="160" y="17" fill="var(--on-dark-soft)">actions, events, policy</text>
    <rect x="20" y="31" width="473" height="26" rx="5" fill="var(--accent)"/><text x="32" y="48" font-weight="800" fill="var(--on-dark)">Industry product</text><text x="200" y="48" fill="var(--on-accent-soft)">domain rules</text>
    <rect x="40" y="62" width="453" height="26" rx="5" fill="var(--accent-bright)"/><text x="52" y="79" font-weight="800" fill="var(--on-dark)">Customer configuration</text>
    <rect x="60" y="93" width="433" height="26" rx="5" fill="var(--tint)"/><text x="72" y="110" font-weight="800" fill="var(--brand-dark)">Live state</text>
  </g>
</svg>
```

## 15. Sources table with evidence tags

The last page. One row per subject: the source with its location and date, and the evidence tag with a short qualifier. Follow it with an evidence key and a "not covered" note. Template: `strategy-paper.html`, page 15.

```html
<table>
  <thead><tr><th style="width:22%">Subject</th><th style="width:50%">Source</th><th>Status</th></tr></thead>
  <tbody>
    <tr><td class="lab">Architecture standard</td><td>Document name (library, version, date read)</td><td><span class="tag v">Verified</span> working canonical</td></tr>
    <tr><td class="lab">Scores</td><td>Code review, repository, branch and commit</td><td><span class="tag v">Verified</span> evidence; scores are judgement</td></tr>
    <tr><td class="lab">Competitor</td><td><a href="https://example.com/">example.com</a></td><td><span class="tag c">Vendor claim</span></td></tr>
    <tr><td class="lab">Market map</td><td>Our judgement from the sources above</td><td><span class="tag a">Assumption</span> for discussion</td></tr>
  </tbody>
</table>
```

Evidence tags: `.tag.v` VERIFIED (solid brand-dark), `.tag.c` VENDOR CLAIM (solid grey), `.tag.a` ASSUMPTION (dashed gap colour). Write "Verified · [source or date]" in the tag where space allows.

## 16. Small parts

- `.src`: 8 pt source line under every figure and table, with the tag at the end.
- `.two`: two equal columns, 6 mm gap. A diagram inside one column needs a viewBox 238 wide.
- `.flush`, `.ink`, `.mt-s`, `.mt-m`, `.mt-l`: the only utilities. Prefer them to inline styles.
- `ol.steps`: numbered next steps in a brief.
