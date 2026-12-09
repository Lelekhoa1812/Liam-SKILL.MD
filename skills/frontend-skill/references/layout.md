# Layout

Layout decides what is read first, what belongs together and how much fits in a space. This playbook changes structure inside the current visual identity; replacing the identity belongs to [new-work.md](new-work.md). The concrete widths, tap target size and control rules live in [layout-rules.md](layout-rules.md); read it alongside this file.

## Mode and platform

- **Operate and Read** surfaces: predictable placement, steady density and a clear single reading order help people work. Surprise is a cost here.
- **Persuade and Experience** surfaces: asymmetry, overlap and broken grids are available when the chosen visual world supports them and the reading order still holds.
- **Native iOS or Android** screens: navigation patterns, safe areas, size classes and touch targets come from the platform file, [ios.md](ios.md) or [android.md](android.md).

## Diagnose before moving anything

Do two separate reviews and keep their findings apart until both are done, so one does not bias the other. If your agent can run an isolated helper (a subagent or a second session), give it the rendered review with nothing else in context; otherwise do them one after the other and say so in the report.

**Rendered review.** Look at representative states at the target widths. For each question, record the evidence (a screenshot name or a selector):

| Concern | Test | Failing sign |
|---|---|---|
| Reading order | Blur the screenshot until text is unreadable. Can you still point to first, second and third? | Several blocks of equal weight; the eye wanders |
| Grouping | Are related items closer to each other than to unrelated items? | Borders and cards doing the work spacing should do |
| Rhythm | Do spacing values vary between tight (within a group) and generous (between groups)? | One gap value everywhere |
| Fit of structure | Are items placed in equal columns actually equal in importance? | A three-card row where one card matters far more |
| Density | Does information per area suit how often people use the screen? | A daily tool padded like a landing page, or the reverse |
| Adaptation | What reflows, collapses or scrolls at each width? Does focus order still follow the visual order? | Content hidden on mobile without a way to reach it; tab order jumps |
| Extremes | Long titles, empty lists, many items, sticky headers, overlays, 200 per cent zoom | Overlap, clipped text, sideways scroll |

**Source review.** Read the CSS and markup for one-off spacing values, fixed heights on text containers, `overflow: hidden` hiding content, stacking-context and z-index conflicts, and absolute positioning used for normal flow. Code review finds these more reliably than screenshots. A passing linter says nothing about hierarchy or rhythm.

Combine both sets of findings before editing.

## State the plan

Before editing, write five short lines: the main reading or task path; what groups together and what separates; what leads and what supports; the intended density; and what changes at each breakpoint or container size. Pick the simplest structure that expresses those relationships.

## Spacing

- Use one documented scale. A 4 px base (4, 8, 12, 16, 24, 32, 48, 64 and up) gives the small steps that an 8-only scale lacks for dense UI.
- Spacing inside a group should be clearly smaller than spacing between groups; roughly double is a good starting ratio.
- Use `gap` on flex and grid parents for sibling spacing. It keeps spacing on the relationship instead of on each child and avoids collapsing-margin surprises.
- Name reusable spacing by role (`space-inline-sm`, `space-section`) when the project uses tokens.

## Structure

- Group by proximity first; add a container only when proximity cannot do it (for example, items that must be selectable or draggable as a unit).
- Grid for two-dimensional alignment; flex for a single row or column; normal flow for reading content.
- Components that appear in different-width slots respond to their container (container queries), not just the viewport.
- Reflow with intent at narrow widths: decide what moves up, what collapses behind a control and what can scroll inside its own region (wide tables, for instance).
- Keep source order and visual order the same. Visual reordering with `order` or grid placement breaks keyboard and screen reader order.
- Make the hit area of small controls at least the size required in [layout-rules.md](layout-rules.md), even if the visible mark is smaller, by using padding or a pseudo-element.
- Use elevation and shadow only when they explain state or layering, such as a menu above content.
- Make optical adjustments (nudging an icon, balancing a heading) only after looking at the rendered result.

Repeat a pattern where the content is repeated; break it only where the content or priority actually changes.

## Checks

Answer each with evidence from a render or the source, not a bare yes:

- [ ] The blur test shows the intended first, second and third elements.
- [ ] The main path is clear at every supported width.
- [ ] Spacing inside groups is visibly tighter than spacing between them.
- [ ] Density suits how often the screen is used.
- [ ] Long content, empty states, translation and 200 per cent zoom do not break the layout or force sideways scrolling.
- [ ] Keyboard focus order and screen reader order match the visual order.
- [ ] Any checks or linters you ran show no unexplained findings.

Then run [polish](polish.md).
