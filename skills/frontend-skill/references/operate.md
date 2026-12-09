# Operate surfaces in depth (with notes for Read surfaces)

Operate surfaces are where someone is doing a job: app screens, dashboards, admin panels, settings, editors, data tables and internal tools. The short version lives in the mode summary in SKILL.md and in [craft-floor.md](craft-floor.md); directions and comps live in [mode-operate.md](mode-operate.md). This file gives the detailed rules. Read surfaces (documentation, guides, long articles) use the typography and consistency rules here as well, with prose measure and navigation weighted above component density.

## The trust test

Show the screen to someone who uses tools in this category every day. If they can act without pausing to work out a control, it passes. Each pause is a cost paid on every visit.

Operate screens fail less often by being plain than by being odd: a button styled unlike its siblings, a custom dropdown that ignores the keyboard, a display face on a table header, animation between every view. Familiar, consistent and quick beats novel. Brand shows in precision: alignment, spacing, state design and copy.

## Typography

- **Start with one family.** A well-made sans with several weights covers headings, labels, data and body. A second family needs a job, usually monospace for code or identifiers.
- **Use fixed rem sizes, not viewport-scaled ones.** People view tools at a stable size, and a heading that shrinks because a panel narrowed looks broken.
- **Keep the scale tight.** A ratio of about 1.125 to 1.2 between steps suits the many text levels a tool needs; a wide ratio makes dense screens shout.
- **Use tabular figures for numbers that align or change.** Columns of amounts, timers and counters should not jitter as digits change.
- **Measure applies to prose, not data.** Keep paragraphs to roughly 60 to 75 characters a line; tables and log views may run much wider.
- **Read surfaces:** body text at least 16 px, line height around 1.5, headings that form a usable outline, and a visible table of contents or section navigation on long pages.

## Colour

- **Default to restrained:** tinted neutrals plus one accent. A single surface may earn more, such as a report where one category colour carries the story, but restraint is the starting point.
- **The accent marks action and state,** not decoration: the primary button, the current selection, focus, and status.
- **Define the state set once:** default, hover, focus, active, selected, disabled, loading, and the four status colours (error, warning, success, information). Give each a token and use it everywhere.
- **Separate regions with a second neutral,** a slightly different tone for side bars, toolbars and panels, rather than heavy borders.
- **Never let colour be the only signal.** Pair status colours with an icon or text so the state survives colour blindness and greyscale screenshots.

## Layout and density

- **Respond structurally.** At narrow widths, collapse the side navigation, stack panels and switch wide tables to a scrollable or card form. Do not rely on shrinking type.
- **Choose density for the task.** Daily users of a data tool want more rows per screen; occasional users of settings want more air. Offer a density toggle only if both groups are real.
- **Keep headers and key columns in view.** Sticky table headers and a sticky first column stop people losing their place in long or wide data.
- **Align to a grid.** Labels, values and actions in a form or table should share edges; misalignment is the first thing expert users notice.

## Components and states

- **Every interactive component has all its states designed:** default, hover, focus, active, disabled, loading and error. A component missing half of these is unfinished.
- **Load with skeletons that match the final layout,** not a spinner in the middle of the content. The layout should not jump when data arrives.
- **Make empty states useful:** say what will appear and give the action that makes it appear. See [onboard.md](onboard.md) for empty-state patterns.
- **One vocabulary per surface.** The same button shapes, field styles, icon set and wording for the same action. If Save looks different in two places, one of them is wrong.
- **Explain disabled controls.** A disabled button with no reason is a dead end; add a hint or keep it enabled and validate on press.
- **Let overlays escape their containers.** A dropdown positioned inside an ancestor with `overflow: hidden` or `overflow: auto` gets clipped. Use the native `<dialog>` element, the popover attribute, fixed positioning or a portal.

## Keyboard and efficiency

- Every action reachable by mouse is reachable by keyboard, in visual order, with a visible focus style.
- Frequent actions get shortcuts, and the shortcuts are discoverable (shown in menus or tooltips, and in a help sheet).
- Bulk selection and bulk actions exist wherever people act on more than a handful of items.
- After an action, focus lands somewhere sensible, usually the next item or the updated region, so the next keypress works.

## Motion

- Most transitions run 150 to 250 ms. People are mid-task; they should not wait for choreography.
- Motion explains a change of state (opened, saved, moved, failed). Nothing else animates.
- No staged entrance sequences on load. A tool should open straight into the task.
- Respect the reduced-motion preference by replacing movement with an instant change or a short fade.

## Avoid on Operate surfaces

- Animation that carries no state.
- Inconsistent controls for the same action across screens.
- Display or decorative faces on labels, buttons, table headers or data.
- Custom versions of standard controls (scroll bars, selects, date fields, modals) built for flavour and missing native behaviour.
- Saturated colour on inactive or resting elements.
- A modal as the first answer. Try inline editing, an expanding row or a side panel first; reserve modals for decisions that must interrupt.

## Allowed on Operate surfaces

These would look timid on a Persuade surface and are right here:

- the system font stack or a familiar sans;
- standard navigation: top bar with side navigation, breadcrumbs, tabs, a command palette;
- high information density where users need it;
- the same visual vocabulary on every screen, with personality kept for small, rare moments rather than whole pages.
