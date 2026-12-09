# Extract

This playbook turns repeated styling and markup into shared tokens and components, then moves existing code onto them. The aim is less drift between screens, not a bigger library.

## Find the home first

Locate where shared UI already lives: a component folder, a package in a monorepo, a token file, a theme object. Read how it names things, how it exports them, and how tokens are layered.

If there is no shared location yet, do not invent one. Ask the user where it should live and what shape it should take (a folder in the app, a separate package, a token file format), because that decision outlives this task.

## What qualifies

Extract a pattern when it appears at least three times **with the same purpose**. Two buttons that look alike but do different jobs (a destructive confirm and a neutral submit) stay separate, because they will need to diverge. Copying something twice is cheaper than a wrong abstraction.

| Candidate | Extract when | Leave alone when |
|---|---|---|
| Colour, spacing, radius, shadow values | the same value carries the same meaning in several places | it is a one-off tuned to one illustration |
| Type styles | a size, weight and line-height combination repeats for one role | it is a single display moment |
| Components | the markup, behaviour and accessibility wiring repeat | only the look repeats |
| Layout patterns | a form row, toolbar or empty state recurs | the arrangement depends on page-specific content |
| Motion | durations and curves repeat for the same kind of change | it is the surface's one authored sequence |

Also collect near-duplicates: three slightly different greys, two card paddings 2 px apart. These are usually one value that drifted, and choosing the right one is part of the work.

## Token structure

Use tiers so values can change without touching components:

1. **Primitives** hold raw values: `blue-600`, `space-4`.
2. **Semantic tokens** say what a value is for: `color-action`, `space-stack-md`.
3. **Component tokens**, only where a component needs its own override: `button-padding-x`.

Components read semantic or component tokens, never primitives. Name tokens by purpose, not appearance: `color-danger` survives a rebrand, `color-red` does not. Do not create a token for every value; a token should mean something.

## Component rules

- The API follows existing conventions in the codebase: prop naming, how variants are expressed, how children and slots work.
- Defaults cover the most common use, so most call sites pass few props.
- Variants come from real uses found in the code, not imagined future ones.
- Accessibility is built in once: roles, accessible names, keyboard handling, focus management and visible focus. Every consumer then gets it for free.
- Types are complete and props are documented where the project documents them.
- A component so generic that every caller has to configure it heavily has not removed any duplication.

## Migrate in steps

1. Create the shared token or component.
2. Search for every instance of the pattern, including near-duplicates.
3. Replace call sites in small batches, checking each batch visually and functionally against the old version.
4. Delete the old implementations and any styles left unused.
5. Run the project's tests, type checks and any visual regression suite.

Leave call sites that genuinely differ in purpose, and list them in the report with the reason.

## Document

Add each new token and component to whatever catalogue the project keeps: when to use it, when not to, its variants and a short example. If DESIGN.md records the token set, report that it needs updating rather than rewriting it as a side effect.

## Checks

- [ ] Every extracted item had three or more same-purpose uses.
- [ ] Names follow the existing conventions and describe purpose.
- [ ] Components read semantic tokens only.
- [ ] Every old instance is migrated or listed as an intentional exception.
- [ ] Before and after screenshots match for each migrated screen, apart from intended fixes to drift.
- [ ] Dead code from the migration is gone, and tests and type checks pass.
