# Typeset

Type carries the content, the hierarchy and much of the voice. This playbook improves how the current typefaces are used. Replacing the faces creates a new identity, which belongs to [new-work.md](new-work.md), and DESIGN.md then needs updating, so confirm with the user before going there.

## Mode and platform

- **Operate and Read** surfaces: legibility, scanning speed and a stable set of roles come first. One well-tuned family with a fixed scale is often all a product needs.
- **Persuade and Experience** surfaces: display type can carry the voice, with strong size contrast and sizes that respond to the viewport.
- **Native iOS or Android** screens follow [ios.md](ios.md) or [android.md](android.md), including system text styles and the user's text size setting.

## Review in two passes

Keep the two passes apart and combine them at the end. If your agent can run an isolated helper, give it the first pass with nothing else in context; otherwise run them in sequence and say so.

**Pass 1: inventory what renders.** From computed styles, list every distinct combination of family, size, weight, line height and letter spacing in use, and which role each serves (page title, section heading, body, label, caption, data, code). Note the file or selector for each. Then ask:

| Question | Failing sign |
|---|---|
| Does each family have a job no other family does? | two sans families used interchangeably |
| Can each role be told apart at a glance? | adjacent roles differ by 1 or 2 px, or by one weight step |
| Is the same role styled the same way everywhere? | three slightly different card titles |
| Is body text comfortable to read? | lines over about 80 characters; line height under 1.4 |
| What breaks under stress? | long headings overflow; translated labels wrap badly; a missing weight is faked by the browser |
| Is loading clean? | invisible text while fonts load; a visible jump when they arrive; weights shipped but never used |

**Pass 2: read the source.** Look for sizes set in inline styles, computed in scripts or hard-coded in pixels, since these escape a computed-style sample. A linter pass is a minimum, not proof of good typography.

## Define the roles

Write the role list before editing: each role's name, size, weight, line height and where it is used. Name tokens by purpose (`text-heading-2`, `text-label`), not by value (`text-18`).

- Use the fewest roles and families that make the hierarchy obvious.
- Distinguish roles with more than one cue: size and weight, or size and colour, or size and spacing. Size alone needs large steps; a ratio of 1.2 or more between adjacent sizes is a sensible minimum.
- Add a second family only when it does a job the first cannot (for example, monospace for code or a display face for headlines).

## Reading text

- Body text on the web is at least 16 px (1 rem) unless a dense data role, a platform convention or a user setting justifies smaller.
- Keep prose between about 45 and 75 characters per line; `max-width` in `ch` units makes this easy.
- Body line height around 1.4 to 1.6; headings tighter, around 1.1 to 1.3. Longer lines need more leading than shorter ones.
- Light text on a dark background looks thinner and tighter. Compensate with a little more line height, slightly wider letter spacing, and one weight step heavier if the face needs it.
- Separate paragraphs with space or with a first-line indent, not both.
- Large display sizes usually need slightly tighter letter spacing; small caps and all-caps labels need slightly wider.

## Details

- Use tabular figures (`font-variant-numeric: tabular-nums`) in tables, prices and anything that updates in place, so digits do not jiggle.
- Use real quotation marks, apostrophes and dashes; a proper ellipsis character in truncated text.
- Prevent single-word last lines in headings with `text-wrap: balance`, and in short paragraphs with `text-wrap: pretty` where supported.

## Loading

- Ship only the weights and styles actually used; subset to the needed character ranges.
- Use `font-display: swap` for body text (or `optional` where a brief flash of fallback is worse than never swapping), and preload only the one or two files needed above the fold.
- Tune the fallback with `size-adjust` and the ascent and descent overrides so the swap does not shift layout.

## Scaling and access

- Set sizes in `rem` or `em` so browser text settings apply. Never lock the root size in pixels.
- Text must stay usable at 200 per cent zoom (WCAG 1.4.4) and when users increase line, letter and word spacing (WCAG 1.4.12). Containers that hold text should not have fixed heights.
- On native platforms, respect the system text size setting up to its largest sizes.
- Dense product screens keep fixed role sizes; reserve fluid, viewport-based sizing for marketing display type, and clamp it so it never goes below the body size.

## Checks

Answer each with evidence from a render or the source:

- [ ] With the text blurred, page title, section heading, body and metadata are still distinguishable.
- [ ] Each role is styled identically wherever it appears.
- [ ] Prose measure and line height are in range at every supported width and in a longer language.
- [ ] No invisible text or layout shift while fonts load; unused font files are gone.
- [ ] 200 per cent zoom and increased text spacing leave everything readable and nothing clipped.
- [ ] The type still belongs to this product's established look.

Then run [polish](polish.md).
