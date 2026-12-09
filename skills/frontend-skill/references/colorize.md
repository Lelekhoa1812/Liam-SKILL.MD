# Colorize

Ask first, if no tokens or brand guide answer it: which colours are fixed brand commitments? Those are inputs, not suggestions.

This playbook adds colour to a surface that is too grey to show hierarchy or state. It works inside the current visual identity. If the request really means "give this product a new identity", stop and use [new-work.md](new-work.md) instead.

## Start from what is fixed

Before choosing anything, list:

- brand colours confirmed in DESIGN.md, tokens or shipped assets;
- semantic colours already in use for success, warning, error and information, and any domain convention (for example red and green in trading screens mean opposite things in some markets);
- existing themes (light, dark, high contrast) and whether charts or maps also draw from the palette;
- places where the grey design hides something: which button is primary, which row is selected, which item is in error.

The last list is the work. Colour goes where hierarchy or state is currently invisible.

## Decide the dose

- **Operate and Read** surfaces: colour marks action, selection, status and wayfinding. Keep it scarce so it keeps its signal; an accent that appears everywhere stops pointing at anything.
- **Persuade and Experience** surfaces: colour may own whole regions and set the mood, when the chosen visual world supports it.

Write one line before editing: the temperature (warm, cool, neutral), the dominant colour, and roughly how much of the screen it covers. The amount should follow the brief, not a fixed percentage.

## Roles, then values

Define roles first and give each one a token. Raw hex values scattered through components are what make later theming hard.

| Role | Covers | Rule |
|---|---|---|
| Canvas and raised surfaces | page, cards, popovers | steps in lightness, not new hues |
| Text: primary and secondary | body, labels, metadata | both pass contrast on every surface they sit on |
| Action | primary buttons, links | one colour, reserved for things that act |
| Focus and selection | focus rings, selected rows | visible on every surface, including the action colour |
| Borders and dividers | separators, inputs | quiet; input borders still need 3:1 |
| Status | success, warning, error, information | consistent meaning everywhere; never decoration |
| Data | chart series, scales | handled with the dataviz skill when charts are involved |

Theme changes remap these semantic tokens to different primitive values; components should never reference a primitive directly.

## Choosing values

- Use the colour space the project already uses. For a new web palette, OKLCH is easiest to reason about: lightness and chroma can be stepped independently and hue stays stable across a ramp.
- Pick the hue from the product's meaning and its visual world, not from category habit (blue for finance, green for health).
- In a ramp, lower the chroma as lightness approaches white or black. High chroma at the extremes falls outside what screens can show and turns muddy or neon.
- Prefer solid tokens to stacked semi-transparent layers. Alpha makes contrast depend on whatever sits behind, so it cannot be verified once.
- Tint neutrals towards the brand hue only if it makes the surface hang together. Plain grey is a valid choice.
- Secondary text on a coloured surface is a darker or lighter step of that surface's hue, not a generic grey that looks washed out on it.

## Placing colour

- Give the strongest colour a clear region or role. Many tiny accents scattered around read as noise.
- The primary action keeps its colour to itself. If decoration uses the same colour, the button stops standing out.
- Status colours always come with a second cue: an icon, a word or a position. About one in twelve men has a red-green colour vision deficiency.
- Dark theme is designed, not inverted: raised surfaces get lighter, saturated colours are toned down so they do not glow, and contrast is rechecked.

## Contrast floor

These are WCAG 2.2 AA minimums, checked on computed colours, not by eye:

| Content | Minimum ratio |
|---|---|
| Body text (below 24 px, or below about 18.7 px bold) | 4.5:1 |
| Large text | 3:1 |
| Control boundaries, icons that carry meaning, focus indicators | 3:1 against adjacent colours |

Check hover, pressed, disabled, selected and focus states, text over images, and every theme. Run a colour vision deficiency simulation on screens that use status colour.

## Checks

- [ ] Every colour in the diff maps to a role token or a stated atmospheric purpose.
- [ ] Squinting at the screen, the eye lands on the intended action or state first.
- [ ] The palette holds up on dense, empty, error and loading states, not just the happy path.
- [ ] Each theme was composed and checked on its own.
- [ ] All pairs meet the contrast floor, and no information depends on colour alone.
- [ ] The result still looks like this product.

Then run [polish](polish.md) for the final pass.
