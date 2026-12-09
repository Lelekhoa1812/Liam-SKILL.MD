# Quieter

This playbook lowers the intensity of a surface that shouts: too much colour, weight, effect or motion competing at once. The result should be calmer and easier to use while keeping the product's character. Quiet done carelessly turns generic, so every reduction needs a reason.

Ask first, if the context does not show it: who uses this surface and does any part of it need energy (a sale banner, a launch page)? Some loudness is the brief.

## What quieter means by mode

- **Persuade and Experience** surfaces: a tighter palette, more space, calmer type. Drama is turned down, not removed; the point of view stays.
- **Operate and Read** surfaces: less visual noise. Fewer tinted backgrounds, flatter containers, less colour and motion, so the interface steps back behind the task.

## Find the sources of noise

Check each source and note what you measured. Fix the biggest two or three; leave what already works.

| Source | How to measure | Usual fix |
|---|---|---|
| Saturation | count fully saturated colours on screen; note large saturated areas | lower chroma; keep full strength for one accent |
| Hue count | count distinct hues outside status colours | reduce to the brand hue plus neutrals |
| Weight | count elements at bold or heavier in one view | keep heavy weight for one or two anchors |
| Scale jumps | ratio between the largest and smallest text | narrow the range on Operate surfaces |
| Effects | shadows, glows, gradients, blurs, textures per component | at most one effect per element, and only where it shows layering |
| Lines and boxes | borders and dividers that spacing could replace | remove or lighten them |
| Motion | animations running without user input; travel distance | remove decorative motion; shorten distances |
| Density | elements per viewport; spacing between groups | more space between groups, fewer items above the fold |

## Keep the anchors

Before reducing anything, pick the elements that must stay prominent: usually the page title, the primary action and any status that needs attention. Quieting works by lowering everything around them, not by lowering them too. A page where everything is small, light and grey has no hierarchy and is harder to use.

## Reductions that work

**Colour**
- Reduce chroma on large areas; a strong colour covering a whole band can often drop by a quarter to a third of its chroma and still read as the brand.
- Let neutrals carry most of the screen, with the accent reserved for action and selection.
- Neutrals tinted slightly towards the brand hue feel calmer than pure grey without adding noise.
- Text on a coloured surface uses a darker or lighter step of that surface's hue, not a neutral grey.
- Keep contrast high where it matters (body text, primary action) and soften it on secondary chrome such as dividers.

**Weight and type**
- Step heavy weights down (black to semibold, bold to medium) except on the anchors.
- Shrink the gap between the largest and smallest sizes on Operate surfaces.
- Express hierarchy with size, weight and space instead of extra colour.

**Effects and shape**
- Remove gradients, glows, textures and stacked shadows that do not show elevation or state.
- Replace boxes with spacing where grouping is already clear.
- Bring extreme corner radii and custom shapes back towards the system's standard values.

**Motion**
- Remove animation that does not confirm an action or explain a change.
- Shorten travel to roughly 8 to 16 px and use a gentle ease-out; drop bounce and elastic curves.
- Stop anything that loops on its own unless it is the content.

**Composition**
- Snap stray elements back to the grid.
- Even out spacing that varies without reason, while keeping the difference between gaps inside and between groups.

## Traps

- Removing all colour. Quiet is not greyscale.
- Making every element the same size and weight.
- Lowering contrast below the WCAG floor in the name of softness: 4.5:1 for body text, 3:1 for large text and control boundaries.
- Hiding affordances. Buttons still need to look pressable and links still need to look like links.
- Discarding the one idea that made the design distinctive.

## Checks

- [ ] The anchors chosen at the start are still the first things the eye finds.
- [ ] Every reduction in the diff traces to a source in the noise table.
- [ ] Tasks are as quick to complete as before.
- [ ] Contrast still meets the floor, and controls still look interactive.
- [ ] Shown to someone unfamiliar, the surface is still recognisably this product.

Then run [polish](polish.md) for the final pass.
