# Critique

A critique is a structured design review of one surface. It judges whether the design serves its people and its product, backs every judgement with evidence, and ends by asking the user which problems to take on. The report is written in the chat reply; it is not saved to a file unless the user asks.

## Contents

- [Rules that hold on every run](#rules-that-hold-on-every-run)
- [Step 1: Pin the target](#step-1-pin-the-target)
- [Step 2: Run two separate passes](#step-2-run-two-separate-passes)
- [Pass A: design judgement](#pass-a-design-judgement)
- [Pass B: evidence checks](#pass-b-evidence-checks)
- [Step 3: Merge the passes](#step-3-merge-the-passes)
- [Report layout](#report-layout)
- [Step 4: Close with questions](#step-4-close-with-questions)
- [Step 5: Plan after the answers](#step-5-plan-after-the-answers)
- [Supporting references](#supporting-references)

## Rules that hold on every run

1. **Two passes, kept apart.** Pass A (design judgement) and Pass B (evidence checks) both run, and neither sees the other's output until the merge. Reason: measured findings such as contrast ratios anchor a reviewer, who then stops looking at composition and fit.
2. **Pass A is recorded first.** When the passes run in sequence in one context, write down Pass A's findings before starting Pass B. Reason: once a tool output is visible it cannot be unseen.
3. **The method is declared.** The report's first line says how the passes ran. Reason: a reader must be able to tell a full critique from a shortcut.
4. **A check that did not run is named.** If any Pass B check cannot run here, the report names it and gives the concrete reason ("no browser tool in this session"). An unexplained gap counts as a failed critique.
5. **Look at it rendered.** If the surface can be viewed and a browser tool is available, inspect the rendered page, not only the source. Reason: spacing, overflow and contrast on real content often differ from what the code suggests.
6. **The questions come last.** The reply ends with the closing questions (or the skip line). Nothing follows them. Reason: in many agents, text written after a structured question stays hidden until the user answers, so a report placed after it looks as if it never ran.

## Step 1: Pin the target

Turn the request into one concrete file path or URL before anything else.

- Prefer a source path to a local dev-server address when both point at the same surface; ports change between sessions, paths do not.
- "The pricing page" becomes the page's source file; "the invite dialog" becomes the dialog component; "this screen" becomes the open file or current URL.
- If two candidates fit, ask which one. Reviewing the wrong surface wastes the whole run.

## Step 2: Run two separate passes

- **If the agent can start sub-agents**, run Pass A and Pass B as two parallel sub-agents. Give each only the target and its own section of this file.
- **If it cannot** (no sub-agent tool in this session, or the user declined), run Pass A, record its findings, then run Pass B. "Cannot" means unavailable, not slower.
- Show the user nothing until the merge.
- With browser automation, each pass opens its own new tab. Never reuse a tab that is already open, even on the right address, because it may carry state from earlier work.

## Pass A: design judgement

Read the relevant source, view the rendered surface if possible, and walk the primary task end to end including one failure path. Judge as a design lead would.

Cover, in this order:

1. **Fit to this product.** Could an unrelated product ship this layout, palette and copy unchanged? Name the choices that are specific to this product and the ones that are interchangeable. Decide this before seeing any Pass B output.
2. **The whole surface.** Hierarchy, information structure, composition, typography, colour, states (loading, empty, error, success), copy, and edge cases.
3. **Heuristic scorecard.** Grade the ten heuristics using [critique-heuristics.md](critique-heuristics.md), marking `n/a` only where that file allows.
4. **Cognitive load.** Run the checklist and chunk count in [critique-cognitive-load.md](critique-cognitive-load.md).
5. **Emotional arc.** Where does the experience peak and where does it end? People judge an experience largely by its most intense moment and its final one, so a strong middle with a clumsy confirmation screen still leaves a poor memory. Check that high-stakes moments (payment, deletion, sending) carry reassurance.
6. **Lenses.** Walk the primary task through two or three lenses from [critique-personas.md](critique-personas.md).

Pass A returns: the fit verdict, the scorecard, cognitive-load failures, the emotional arc, two or three strengths, three to five priority issues, lens findings, smaller notes, and two or three questions worth asking about the design.

## Pass B: evidence checks

Work from the markup, styles and components, and from the rendered page where a browser tool is available. Check:

- body text contrast below 4.5:1, large text and UI component contrast below 3:1, or below the project's stated target;
- controls without an accessible name, role or state, and any interactive element without a visible focus style;
- touch targets smaller than 44 by 44 px;
- horizontal scrolling or fixed widths that break at 320 px;
- hard-coded colours, spacing or font sizes where the project defines tokens;
- generic decorative patterns repeated across the surface that carry no product meaning;
- anything a standard automated accessibility checker would report, confirmed by hand before it is listed.

In the browser: open a new tab, use a local or static address rather than `file://` unless the tool supports it, check the layout at a narrow and a wide width, and read the console for errors. Do not inject scripts or overlays into the page.

Confirm each candidate finding in context and mark false positives as such. Pass B returns: findings with counts and file locations, browser observations, false positives, and any check that could not run, with its reason.

## Step 3: Merge the passes

Combine, do not concatenate. Sort every finding into one of four groups and say which group it came from:

- **Both passes found it.** Highest confidence; usually a priority issue.
- **Only Pass B found it.** A measurable defect the design review missed; check whether it changes a heuristic grade.
- **Only Pass A found it.** A judgement no tool can make; keep it, with its evidence.
- **False positive.** A Pass B hit that is fine in context; list it so nobody "fixes" it later.

## Report layout

Write the report in this order. Use headings so it can be scanned.

1. **Method line**, first line of the reply, in one of two forms:
   `Method: two sub-agents (A: <id>, B: <id>)` or `Method: one context, A then B (<reason>)`.
2. **Verdict.** Three or four sentences: what works, what does not, and the single biggest opportunity.
3. **Fit to this product.** Pass A's judgement, then what Pass B added (counts and locations), browser observations or the reason there were none, and false positives.
4. **Scorecard.** A table with columns `#`, `Heuristic`, `Grade`, `Key finding`, and a total row giving the sum over the applicable maximum, the percentage and the band. List any `n/a` heuristics and their reasons below the table.
5. **Cognitive load.** The short block described in the cognitive load reference.
6. **Strengths.** Two or three, each saying why it works so it survives the next round of changes.
7. **Priority issues.** Three to five, most important first. Each one carries:
   - a severity tag from [the severity scale](critique-heuristics.md#severity-scale-p0-to-p3) and a one-line name;
   - the evidence (element, screen, what happens);
   - who it hurts and how;
   - a concrete fix;
   - the playbook from the table in [SKILL.md](../SKILL.md) that would carry the fix.
8. **Lens findings.** One line per red flag, in the format the lens reference gives.
9. **Smaller notes.** Brief, P2 and P3 items not already listed.
10. **Questions about the design.** Two or three that challenge an assumption, for example whether a step needs to exist at all.

Writing rules for findings:

- Name the element: "the Continue button on step 2", never "some buttons".
- Pair every problem with its effect on a person and with a fix that could be implemented tomorrow.
- Rank honestly. If everything is P1, the ranking tells the team nothing.
- Say it plainly. Hedged feedback ("you might consider exploring") gets ignored.

## Step 4: Close with questions

The report and the questions go in the same reply: report first, questions last. Splitting them across turns loses the questions when the user replies to the report.

Ask with the agent's structured question tool if it has one (for example `AskUserQuestion` in some agents); otherwise ask in chat as a short numbered list with lettered options.

Ask two to four questions, each tied to a finding and each offering two or three concrete options. Draw from:

- **Where to start.** "The biggest problems are in hierarchy, form errors and mobile layout. Which first?"
- **Intended tone**, only if the critique found a mismatch. "The surface reads as formal and cold. Intended, or should it feel warmer or more energetic?"
- **How much to take on.** "Fix the top three, all P0 and P1, or everything listed?"
- **What is off limits**, only if fixes would spread widely. "Should the header and footer stay as they are?"

Never ask generic questions such as "who is your audience?"; the critique should already have answered or flagged that.

Skipping the questions is allowed only when the report lists fewer than three priority issues. Count them. When skipping, end the reply with the literal line `Questions skipped: <reason>`, giving the count. A reply that ends with neither questions nor that line is an incomplete run.

## Step 5: Plan after the answers

Once the user answers, reply with an ordered action list:

1. **`<playbook>`**: what it should fix, with enough detail from the critique that the playbook can start without re-reading the report.

Rules:

- Order by the user's stated priority, then by severity.
- Map every priority issue in scope to exactly one playbook; drop playbooks that would fix nothing.
- Respect the scope and anything marked off limits.
- Use only playbooks from the table in [SKILL.md](../SKILL.md).
- If any fix is planned, end the list with `polish`.

Then tell the user they can run the steps one at a time or together, and that a second critique after the fixes will show the change in the scorecard.

## Supporting references

Read each when its step names it:

- [critique-heuristics.md](critique-heuristics.md): the ten heuristics, how to grade them, totals and bands, and the P0 to P3 severity scale.
- [critique-cognitive-load.md](critique-cognitive-load.md): the load types, the four-chunk budget, the checklist and recurring patterns.
- [critique-personas.md](critique-personas.md): the walk-through lenses, which to choose for each surface, and how to add one from the project's audience.
