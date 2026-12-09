# Craft floor

Read this once the direction is chosen and before you touch UI code. It sets the minimum every built surface must meet. It does not choose a look: a confirmed brief or the committed visual world outranks anything below, and your own habits do not.

Work through it silently. The user wants the result, not a recital of the list.

## Checks on the built result

These are measured on what you built, in one combined review pass, not promised in advance. With a browser tool, look at a desktop and a mobile render. Without one, read the code and state in the report that no render was checked.

| Area | Passes when | Why |
|---|---|---|
| Contrast | Body text, placeholders and small labels reach 4.5:1; text at 24 px, or 18.66 px bold, and above reaches 3:1. Secondary text on a coloured panel is a tint of that panel's hue or the foreground, not a neutral grey. | Below these ratios a share of readers cannot read the text; grey on colour looks muddy and usually fails anyway. |
| Spacing | Related items sit close, unrelated groups sit far apart, and a heading has more room above it than below. Confirm with computed styles, not by eye. | Proximity is how readers see grouping. A heading that floats midway belongs to neither block. |
| Measure and scale | Running text holds about 65 to 75 characters a line; display type stops at about 6rem; letter-spacing never tightens past -0.04em; heading levels differ clearly in size or weight. | Long lines lose the reader at the line break; over-tight tracking makes letters touch. |
| Real copy | The actual text, at its longest, fits at every width without clipping or overflow. | Placeholder copy hides the overflow real copy causes. |
| Depth | A shadow has an offset and a soft blur, so it reads as light from somewhere. | A coloured glow with no offset is ornament, not elevation. |
| Motion | One deliberate moment per surface. Elements are visible by default and animate in with an ease-out curve. Prefer `transform` and `opacity`; anything else must fit the timing limits in [animate](animate.md). | Scattered or identical entrances read as a template, and content hidden until a script runs can stay hidden. |
| States | Every interactive element has hover, keyboard focus, active, disabled, loading, error and empty states where they apply, and every control actually works. | Users meet these states daily; a design that only covers the happy path is half-built. |
| Unstyled defaults | Text selection, the text caret, focus rings, link underline offset, figures in tables (tabular numerals) and, on Persuade, Read and Experience pages, scrollbars use the palette. Operate surfaces keep the system scrollbar. | These parts ship with browser defaults unless someone decides otherwise. Styling them is cheap and is the clearest sign that a person, not a generator, finished the page. |
| Copy | Buttons say what they do. An error says what went wrong and how to recover. Words come from the product's own vocabulary. | Vague labels force users to guess; a bare "Something went wrong" strands them. |
| Coverage | Every requirement in the brief is present and can be found within a few seconds. | A beautiful page missing a requested item has failed the brief. |
| Page structure | The page-kind, section, control, form and copy rules in [layout-rules](layout-rules.md) hold at each width it lists. | Those rules carry the measured detail this table leaves out. |

## Patterns to refuse

Each row below is what generated interfaces produce when nobody decided. The brief's own words can ask for any of them, with one exception marked as a ban. If you notice one arriving by habit, redesign that element rather than toning it down.

| Pattern | What it signals | Earned when |
|---|---|---|
| A small label or "eyebrow" line sitting above a heading | The heading was not trusted to work alone | **Never. This one is a ban.** Remove the label and let the heading carry itself. |
| A grid of equal cards, each an icon, a heading and a sentence, used as the page's structure | No content hierarchy was decided | Rarely; and a card nested inside a card is never right |
| A giant number with a tiny caption and a row of supporting stats | The dashboard-hero template | The number is the product's real, verifiable headline |
| Section numbers such as 01, 02, 03 | Decoration posing as order | The order is information the reader needs |
| A modal dialog for work that could happen inline on the page | The easiest container was chosen | The step must block everything else, such as confirming data loss |
| Gradient-filled text | Emphasis by effect | The brand mark itself is a gradient |
| Frosted glass and blur | Depth by effect | A specific, named optical effect the world needs |
| A thick coloured stripe on one side of a card, callout or list item | A status colour with nowhere better to go | Never wider than 1 px as a default |
| A solid shadow with no blur offset diagonally (`box-shadow: 4px 4px 0`) | A borrowed costume | The world is genuinely neo-brutalist and chose it |
| Sparklines, progress rings or soft rounded boxes standing in for content | Filler that looks like data | They show real data the user needs |
| Monospace type to look "technical" | Costume | The text is code, data or a measurement |
| The platform's default sans or a stock heavy weight as the display voice of a page with its own world | The search for a face stopped at whatever was installed | Never as a fallback. Source and self-host a face that matches the approved lettering. |
| Emoji or Unicode symbols used as icons | No icon system | Never. Use one drawn set, from a library or authored SVG, at one stroke weight. |
| A circle, polygon or radial-gradient mask approximating the edge of a photographed subject | A cheap cut-out | Never. Make a real alpha matte or a cut-out asset, or drop the effect. |
| Light or dark chosen because of the product category | Category habit | Choose from the use scene: who, where, and under what light |

## After the floor

With every check passing, spend the remaining effort on the committed world. The floor is mechanics. When you are torn between a refined, safe rendering and a fully committed one, commit.
