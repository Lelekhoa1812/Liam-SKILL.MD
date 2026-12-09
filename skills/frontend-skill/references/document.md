# Document

This playbook writes `DESIGN.md` at the project root: a record of the project's visual system that other agents and people read before they build a new screen. Its value is consistency. A new screen built from DESIGN.md should look like it belongs without anyone comparing it by eye.

## Contents

- [When to run](#when-to-run)
- [Write boundary](#write-boundary)
- [Choose the path](#choose-the-path)
- [The file format](#the-file-format)
- [Scan path](#scan-path)
- [Seed path](#seed-path)
- [Writing style](#writing-style)
- [Check before handing off](#check-before-handing-off)

## When to run

- The code has a coherent visual system but no DESIGN.md.
- A new visual world has just been built (the [new-work](new-work.md) playbook ends here) and its decisions need recording from the built result.
- DESIGN.md exists but the code has drifted from it.
- A large redesign is about to start and the current state should be captured for comparison.

## Write boundary

- Write one file: `DESIGN.md` at the project root. When the project keeps tokens in a separate file that DESIGN.md mirrors, update that file only if the user or the calling playbook asks.
- Do not change application code, styles or components. If extraction finds inconsistencies, report them; fixing them is another playbook's job.
- If DESIGN.md already exists, show it to the user and ask whether to refresh it, replace it or merge into it. Never overwrite it silently; it may hold decisions the code does not show.
- Keep product truth out. Audience, positioning and voice belong in PRODUCT.md. Copy a line across only when it is a lasting brand commitment that constrains the visuals, such as a fixed logo colour or an accessibility target.

## Choose the path

Always start by scanning (step 1 of the scan path).

- **Scan path** (the usual case): the project has tokens, components or a rendered site. Extract what is there, then ask the user only for the descriptive language code cannot supply.
- **Seed path:** the scan finds no tokens, no components and nothing rendered. Offer the seed path; do not switch to it without saying so.

A request for a seed does not authorise replacing a coherent system that already exists in the code. If one exists, offer the scan path, or route an explicit request for a new identity through [new-work](new-work.md).

## The file format

DESIGN.md follows a published, tool-readable format: optional YAML frontmatter with design tokens, then up to eight markdown sections in a fixed order. The frontmatter is the source of truth for values; the prose explains when and why to use them.

### Frontmatter

Only these top-level token groups are part of the format: `colors`, `typography`, `rounded`, `spacing` and `components`, plus `name` and `description`. Motion, shadows, breakpoints and focus rings have no token group; describe them in prose.

```yaml
---
name: Harbour Ledger
description: Bookkeeping for small marine businesses
colors:
  tide-ink: "#14303d"
  chart-paper: "#f4f1ea"
  signal-orange: "#d9622b"
  signal-orange-pressed: "#b44e1f"
typography:
  heading:
    fontFamily: "ui-serif, serif"
    fontSize: "1.75rem"
    fontWeight: 600
    lineHeight: 1.2
  body:
    fontFamily: "system-ui, sans-serif"
    fontSize: "1rem"
    lineHeight: 1.5
rounded:
  control: "6px"
  panel: "10px"
spacing:
  "1": "4px"
  "2": "8px"
  "4": "16px"
components:
  button-primary:
    backgroundColor: "{colors.signal-orange}"
    textColor: "{colors.chart-paper}"
    rounded: "{rounded.control}"
    padding: "10px 20px"
  button-primary-pressed:
    backgroundColor: "{colors.signal-orange-pressed}"
---
```

Format rules, each with its reason:

| Rule | Reason |
|---|---|
| Reference tokens as `{group.key}`, for example `{colors.tide-ink}`. Components may reference primitives; primitives do not reference each other. | Keeps one place to change each value and avoids reference chains tools cannot resolve. |
| Colour values may be any valid CSS colour. Hex is the most portable, but keep the project's own format (for example `oklch()`) if that is what the code treats as the source. | Converting creates two sources of truth that drift. |
| A component entry may set only `width`, `height`, `size`, `padding`, `rounded`, `typography`, `textColor` and `backgroundColor`. | Other properties are outside the format and tools will reject or drop them. |
| Use the project's own key names (`tide-ink`, `surface-raised`), not generic ones. | The names are how the code and the team already talk. |
| Express variants as sibling keys (`button-primary`, `button-primary-pressed`). | The format has no variant syntax. |
| List only tokens the project actually reuses. | One-off values and invented scale steps make the file untrustworthy. |

### Body sections

Use exactly these headings, in this order, and leave out any that do not apply. Tools find sections by exact heading text, so keep the format's spelling (`Colors`, not `Colours`) even in an Australian English project.

| Order | Heading | Holds |
|---|---|---|
| 1 | `## Overview` | The design thesis, character and density of the whole system. |
| 2 | `## Colors` | Palette grouped by role: primary, then secondary and tertiary if they exist, then neutrals. |
| 3 | `## Typography` | Families, the role hierarchy and the rules for using it. |
| 4 | `## Layout` | Grid, containers, spacing rhythm, density and responsive behaviour. |
| 5 | `## Elevation & Depth` | Shadows, tonal layering, or the statement that the system is flat. |
| 6 | `## Shapes` | Corner radii, borders, clipping and recurring silhouettes. |
| 7 | `## Components` | Per-component character, colours, states and behaviour, including motion and focus treatment. |
| 8 | `## Do's and Don'ts` | Concrete guardrails, each starting with Do or Don't. |

## Scan path

### Step 1: Find the sources

Search in this order, recording each value with the file that defines it:

1. CSS custom properties for colour, type, spacing, radius, shadow, easing and duration.
2. A utility-framework theme configuration, if the project uses one.
3. CSS-in-JS theme objects or token modules.
4. Token files in JSON or the design-tokens community format, and their build output.
5. The core components: button, input, card, navigation, dialog. Note their variants and default styles.
6. The global stylesheet for base type and colour.
7. The rendered site, if a browser tool is available: read computed styles from body text, headings, links, buttons and cards. This catches values applied outside the token system.

### Step 2: Draft the tokens

- **Colours:** group by role. If there is a single accent, record it as primary plus neutrals and leave out secondary and tertiary.
- **Type:** map observed sizes and weights to roles (display, heading, title, body, label), and note the scale ratio and fallback stacks.
- **Depth:** list each shadow and when it appears, or state that depth comes from tone instead.
- **Components:** for each core component, record radius, colours, padding, and hover, focus, pressed and disabled treatment.
- **Layout and shape:** grid, container widths, breakpoints, spacing rhythm, radius strategy and borders.

Write the frontmatter from this draft now. Keep anything a component needs beyond the eight allowed properties for the prose.

### Step 3: Ask for the language code cannot supply

Ask in at most two rounds of up to three questions, waiting for answers between rounds. Use the agent's structured question tool if it has one; otherwise ask in chat with lettered options. Offer two or three concrete options for each, drawn from the extracted values and PRODUCT.md.

- **Design thesis:** one short phrase that sums up the system and can settle disputes ("a ship's logbook: ruled, dense, calm").
- **Character:** three or four adjectives and any look the team has explicitly rejected.
- **Colour names:** descriptive names for the key colours ("Tide Ink", not "blue-900").
- **Depth stance:** flat, layered or raised, and whether shadows are structural or ambient.
- **Component feel:** one phrase for how controls should feel ("firm and quiet").

### Step 4: Write the file

Frontmatter first, then the body sections in order. In each section:

- lead with a sentence of character, then the specifics;
- name each colour descriptively with its token value in parentheses, and say where it is used and why;
- give the type hierarchy as role, weight, size, line height and purpose, one line each;
- record each lasting constraint as a short titled rule, for example "**Rule: one orange per screen.** The signal orange marks the single primary action; a second orange element means one of them is wrong." Use one to three per section where the code or the user supports them;
- in Do's and Don'ts, include only guardrails the code shows or the user confirmed. A choice made for one page is not a system-wide ban.

### Step 5: Review with the user

Show the complete file. Point out the choices that were judgement rather than extraction (colour names, the thesis, the titled rules) and offer to revise any section or add components that were missed.

## Seed path

For a project with nothing built yet. The seed records a visual direction the user chose; it does not invent tokens.

1. **Product context first.** PRODUCT.md must exist. If it does not, run the [init](init.md) playbook first; a visual identity without product context is decoration.
2. **Choose the direction through new-work.** Load [new-work](new-work.md), agree a concrete first surface with the user, and run its steps for creating a visual world. If new-work already did this in the current session, use its result without asking again. Stop once the direction is chosen; do not build.
3. **Write the seed.** Open the file with this comment so nobody mistakes it for an extracted spec:

   ```markdown
   <!-- SEED: direction agreed before implementation. Run the document playbook again once code exists to record real tokens. -->
   ```

   Frontmatter holds `name` and `description` only. Fill the body sections from the chosen direction; where a value is not yet decided, write `[to be decided in implementation]` rather than guessing. Leave out `## Components`, since none exist. Keep the first surface's specific composition in its own brief, not in DESIGN.md.
4. **Confirm.** Show the seed, say clearly that it is a seed, and tell the user to run this playbook again once there is code.

## Writing style

- **Description first, value in parentheses:** "softly rounded controls (6px)", not "rounded-md".
- **Purpose over inventory:** for every token, say where and why it is used.
- **One source per value:** the frontmatter holds the number; prose may name a token but never restates it with a different value.
- **Firm where the evidence is firm:** use "always" and "never" for real invariants and softer wording for provisional choices.
- **No raw class names or file paths in the prose:** they go stale and mean nothing to a reader from another stack.
- **Document what exists:** no invented components, no tokens for one-off values, no sections filled to look complete.
- **Exact headings:** no renamed or extra top-level sections; tools depend on the exact text.

## Check before handing off

- [ ] Frontmatter parses as YAML and uses only the allowed groups and component properties.
- [ ] Every token reference resolves to a defined key.
- [ ] Body headings match the format exactly and appear in order.
- [ ] No value appears in prose with a different number from the frontmatter.
- [ ] Every component documented exists in the code (scan path) or `## Components` is absent (seed path).
- [ ] No product strategy or page-specific decisions copied in from PRODUCT.md or a surface brief.
- [ ] The user has seen the file and either approved it or asked for changes.
