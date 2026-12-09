# Design Critique

## Contents

- [Purpose](#purpose)
- [Hard Invariants](#hard-invariants)
- [Setup](#setup)
- [Assessment Orchestration](#assessment-orchestration)
- [Assessment A: Design Review](#assessment-a-design-review)
- [Assessment B: Technical Checks](#assessment-b-technical-checks)
- [Generate Combined Critique Report](#generate-combined-critique-report)
- [Deliver the Report](#deliver-the-report)
- [Ask the User](#ask-the-user)
- [Recommended Actions](#recommended-actions)
- [Reference Material](#reference-material)

## Purpose

Resolve one stable target, run two independent assessments, synthesise a design critique, and ask the user what to improve next. The chat response is the deliverable. The report is delivered in chat and is not saved to a file.

## Hard Invariants

- Assessment A (design review) and Assessment B (technical checks) are both required.
- Run A and B as two isolated sub-agents when your agent can start sub-agents. They must not see each other's output. If it cannot, run them in sequence in this context: finish and record Assessment A before starting Assessment B. Either way, declare the method in the report header. Undeclared shortcuts make the critique unreliable.
- Assessment A must finish before Assessment B's findings enter the synthesis. Technical output is deterministic, but it still anchors judgement.
- A skipped technical check is a failed critique unless the check cannot run in this environment. If a check cannot run, name the check and the concrete reason.
- Viewable targets require rendered inspection when browser tools are available.
- The question is the LAST thing in the response. Write the entire report first, then ask; nothing follows the question. Prose emitted after a structured question is withheld until the user answers it, so a report written after the question reads as if the critique never ran.
- A run that ends with neither the targeted questions nor a literal `Questions skipped: <reason>` line is an incomplete run. The report is not the finish; the close is.

## Setup

1. **Resolve the target** to a concrete file path or URL. Prefer a source path over a dev-server URL when both identify the same surface; ports drift, paths do not.
   - "the homepage" -> `site/pages/index.astro` or `index.html`
   - "the settings modal" -> the primary component file
   - "this page" -> the current URL or source file

## Assessment Orchestration

Assessment A and Assessment B must not see each other's output. Do not show findings to the user until synthesis.

- **Sub-agents available** (the default): start A and B as two isolated, parallel sub-agents. Give each only the target and its own brief.
- **Sub-agents unavailable** (no sub-agent tool is exposed in this session, or the user declined where the harness asks): finish and record Assessment A, then run Assessment B, then synthesise. Do not start B until A's findings are recorded.
- Declare the path taken in the report header (see Report header provenance). "Unavailable" means exactly that. It does not mean inconvenient.

If browser automation is available, each assessment opens its own new tab. Never reuse an existing tab, even if it is already at the right URL.

## Assessment A: Design Review

Read relevant source files and visually inspect the live page when browser automation is available. Think like a design director.

Evaluate:
- **Design specificity**: Is the composition, interaction, and visual language grounded in this product, or could an unrelated product use it unchanged? Make this judgment before seeing Assessment B's output.
- **Holistic design**: hierarchy, IA, emotional fit, discoverability, composition, typography, color, accessibility, states, copy, and edge cases.
- **Cognitive load**: consult the [Cognitive Load Assessment](critique-cognitive-load.md); report checklist failures and decision points with >4 visible options.
- **Emotional journey**: peak-end rule, emotional valleys, reassurance at high-stakes moments.
- **Usability heuristics**: consult the [Heuristics Scoring Guide](critique-heuristics.md); score all 10 heuristics 0-4, marking any heuristic the mode-applicability rule allows as `n/a` instead of forcing a number.

Return: design-specificity verdict, heuristic scores, cognitive load, emotional journey, 2-3 strengths, 3-5 priority issues, persona red flags, minor observations, and provocative questions.

## Assessment B: Technical Checks

Run the technical and implementation checks, and gather rendered evidence where a browser tool is available. Assessment B is required. When sub-agents are used, keep it isolated from Assessment A until both are complete.

Work from the source: markup, styles, and components. Check for:

- Text and control contrast below 4.5:1 for body text, or below the level the project targets
- Missing or unclear labels, roles, and states; missing visible focus indicators
- Interactive targets smaller than 44 x 44 px
- Horizontal overflow or fixed widths that break on narrow viewports
- Hard-coded colours, spacing, or type where the project has design tokens
- Repeated shortcuts or decorative patterns that would suit an unrelated product
- Anything a standard automated checker would flag, verified by hand

Browser inspection (when browser tools are available and the target is viewable): open the page in a new tab. Use a localhost or static URL for local files, and avoid `file://` unless the browser tool supports it. Check the rendered layout at a narrow and a wide width, and read the console for errors. Do not inject scripts or add overlays to the page.

Verify each candidate finding in context, and mark false positives explicitly.

Return: technical findings with counts and locations, browser observations if applicable, false positives, and any check that could not run, with the concrete reason.

## Generate Combined Critique Report

Synthesise both assessments into a single report. Do NOT simply concatenate. Weave the findings together, noting where the design review and the technical checks agree, where the technical checks caught issues the design review missed, and where technical findings are false positives.

The chat response is the deliverable. Present the full structured critique below in chat; do not replace it with a summary.

Structure your feedback as a design director would:

### Report header provenance

The report's first line MUST declare how the assessments were run, so a shortcut is never silent:
- Dual-agent: `Method: dual-agent (A: <agent-id> · B: <agent-id>)`
- Single-context: `Method: single-context (<reason, e.g. no sub-agent tool exposed>)`

### Design Health Score
> *Consult the [Heuristics Scoring Guide](critique-heuristics.md).*

Present the scores for the 10 usability heuristics as a table:

| # | Heuristic | Score | Key Issue |
|---|-----------|-------|-----------|
| 1 | Visibility of System Status | ? | [specific finding or "n/a" if solid] |
| 2 | Match System / Real World | ? | |
| 3 | User Control and Freedom | ? | |
| 4 | Consistency and Standards | ? | |
| 5 | Error Prevention | ? | |
| 6 | Recognition Rather Than Recall | ? | |
| 7 | Flexibility and Efficiency | ? | |
| 8 | Aesthetic and Minimalist Design | ? | |
| 9 | Error Recovery | ? | |
| 10 | Help and Documentation | ? | |
| **Total** | | **??/[applicable max]** | **[Rating band]** |

The applicable maximum is 4 times the number of heuristics you actually scored: **/40** when all ten apply, **/32** when two are `n/a`. Never print `/40` over a partial set.

Be honest with scores. A 4 means genuinely excellent. Most real interfaces score 20-32 out of 40.

**Mode applicability**: heuristics 7 (Flexibility and Efficiency) and 10 (Help and Documentation) may be scored `n/a` on Persuade and Experience surfaces (landing pages, campaigns, portfolios, bodies of work), as may any other heuristic that genuinely cannot apply to the surface under review. Write `n/a` in the Score cell with a one-line reason, and renormalise the total to the applicable maximum (e.g. **24/32** when two heuristics are n/a) so the rating band stays proportional. State in the report which heuristics were scored n/a and the applicable maximum.

### Design Specificity Verdict

**Start here.** Does the result feel authored for this product, or category-interchangeable?

**LLM assessment**: Your unanchored evaluation of design specificity. Cover overall coherence, structural sameness, category-interchangeable choices, and missed opportunities for product character.

**Technical checks**: Summarise what Assessment B found, with counts and file locations. Note any additional issues it caught that you missed, and flag any false positives.

**Browser observations** (if inspection ran): Summarise what the rendered page showed and any console errors. If browser inspection could not run, say so and give the reason.

### Overall Impression
A brief gut reaction: what works, what doesn't, and the single biggest opportunity.

### What's Working
Highlight 2-3 things done well. Be specific about why they work.

### Priority Issues
The 3-5 most impactful design problems, ordered by importance.

For each issue, tag with **P0-P3 severity** (see [Issue Severity](critique-heuristics.md#issue-severity-p0p3) for definitions):
- **[P?] What**: Name the problem clearly
- **Why it matters**: How this hurts users or undermines goals
- **Fix**: What to do about it (be concrete)
- **Suggested playbook**: Which playbook could address this (from: adapt, animate, audit, bolder, clarify, colorize, critique, delight, distill, document, harden, layout, onboard, optimize, overdrive, polish, quieter, shape, typeset)

### Persona Red Flags
> *Consult the [Personas reference](critique-personas.md).*

Auto-select 2-3 personas most relevant to this interface type (use the selection table in the reference). If the project supplies design context (audience and brand information), also generate 1-2 project-specific personas from it.

For each selected persona, walk through the primary user action and list specific red flags found:

**Alex (Power User)**: No keyboard shortcuts detected. Form requires 8 clicks for primary action. Forced modal onboarding. High abandonment risk.

**Jordan (First-Timer)**: Icon-only nav in sidebar. Technical jargon in error messages ("404 Not Found"). No visible help. Will abandon at step 2.

Be specific. Name the exact elements and interactions that fail each persona. Don't write generic persona descriptions; write what broke for them.

### Minor Observations
Quick notes on smaller issues worth addressing.

### Questions to Consider
Provocative questions that might unlock better solutions:
- "What if the primary action were more prominent?"
- "Does this need to feel this complex?"
- "What would a confident version of this look like?"

**Remember**:
- Be direct. Vague feedback wastes everyone's time.
- Be specific. "The submit button," not "some elements."
- Say what's wrong AND why it matters to users.
- Give concrete suggestions. Cut "consider exploring..." entirely.
- Prioritize ruthlessly. If everything is important, nothing is.
- Don't soften criticism. Developers need honest feedback to ship great design.

## Deliver the Report

Write the full report into the chat response now. This is the deliverable, and it is not saved to a file. Compose it once, here, and then move straight on to Ask the User.

Do not hold the report back for any other step. Nothing else in this playbook produces output that replaces it.

## Ask the User

**After presenting findings**, use targeted questions based on what was actually found. Ask the user directly to clarify what you cannot infer. These answers will shape the action plan.

Ask the questions with your agent's structured question tool; if none, ask in chat. Send them in the same message that carries the report: the report is written out first and the questions come last. Do not split the two across turns, because a turn that ends on the report never gets its questions.

Ask questions along these lines (adapt to the specific findings; do NOT ask generic questions):

1. **Priority direction**: Based on the issues found, ask which category matters most to the user right now. For example: "I found problems with visual hierarchy, color usage, and information overload. Which area should we tackle first?" Offer the top 2-3 issue categories as options.
2. **Design intent**: If the critique found a tonal mismatch, ask whether it was intentional. For example: "The interface feels clinical and corporate. Is that the intended tone, or should it feel warmer/bolder/more playful?" Offer 2-3 tonal directions as options based on what would fix the issues found.
3. **Scope**: Ask how much the user wants to take on. For example: "I found N issues. Want to address everything, or focus on the top 3?" Offer scope options like "Top 3 only", "All issues", "Critical issues only".
4. **Constraints** (optional; only ask if relevant): If the findings touch many areas, ask if anything is off-limits. For example: "Should any sections stay as-is?" This prevents the plan from touching things the user considers done.

**Rules for questions**:
- Every question must reference specific findings from the report. Never ask generic "who is your audience?" questions.
- Keep it to 2-4 questions maximum. Respect the user's time.
- Offer concrete options, not open-ended prompts.
- Skipping is allowed only when the report listed **fewer than 3 Priority Issues**. Count them; do not judge the findings "straightforward" by feel. At 3 or more, the questions are required.

**Final-question gate.** The user-visible response must either include the targeted questions or carry the literal line `Questions skipped: <reason>` naming the count that permitted the skip. Each question must include 2-3 concrete answer options tied to the actual critique findings. Do not end with only open-ended questions, and do not end with neither: stopping after the report, having asked nothing and printed no skip line, is the most common way this playbook fails.

## Recommended Actions

**After receiving the user's answers**, present a prioritised action summary reflecting the user's priorities and scope from Ask the User.

### Action Summary

List recommended playbooks in priority order, based on the user's answers:

1. **playbook-name**: Brief description of what to fix (specific context from critique findings)
2. **playbook-name**: Brief description (specific context)
...

**Rules for recommendations**:
- Only recommend playbooks from: adapt, animate, audit, bolder, clarify, colorize, critique, delight, distill, document, harden, layout, onboard, optimize, overdrive, polish, quieter, shape, typeset
- Order by the user's stated priorities first, then by impact
- Each item's description should carry enough context that the playbook knows what to focus on
- Map each Priority Issue to the appropriate playbook
- Skip playbooks that would address zero issues
- If the user chose a limited scope, only include items within that scope
- If the user marked areas as off-limits, exclude playbooks that would touch those areas
- End with polish as the final step if any fixes were recommended

After presenting the summary, tell the user:

> You can ask me to run these one at a time, all at once, or in any order you prefer.
>
> Run this critique again after fixes to see your score improve.

---

## Reference Material

The assessments above use three supporting references. Read each when the assessment step names it:

- [critique-cognitive-load.md](critique-cognitive-load.md): the cognitive load checklist, the working memory rule and common violations.
- [critique-heuristics.md](critique-heuristics.md): how to score the 10 usability heuristics 0 to 4, the score summary and the P0 to P3 issue severity definitions.
- [critique-personas.md](critique-personas.md): five personas to walk through the design, how to pick them and how to add project-specific ones.
