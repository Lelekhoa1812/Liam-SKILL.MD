---
name: frontend-skill
description: "Designs, redesigns, critiques, audits, polishes, hardens or animates a web or native app interface: landing pages, app screens and dashboards, components, forms, settings, onboarding and empty states, plus design tokens and design-system documents (PRODUCT.md, DESIGN.md). Covers hierarchy, layout, spacing, typography, colour, motion, responsive and right-to-left behaviour, keyboard and focus, UX copy, loading and error states, and behaviour specs for multi-screen flows, with a static lint for focus, motion, image-size and token-drift defects. Use when someone asks to redesign or critique a screen, declutter a dashboard, polish before launch, make a page bolder or calmer, add animation, extract tokens, write a design system, or otherwise improve how an interface looks or behaves. Not for charts or data visualisation (use dataviz), formal WCAG conformance evidence (use accessibility-audit), server or database slowness (use performance-investigation), or backend-only work."
---

# Frontend design

Interface work goes wrong in two predictable ways: it comes out generic, or it comes out unfinished in the states nobody looked at. This skill guards against both. It picks a playbook for the request (critique, polish, harden and so on), applies one shared quality floor to every UI edit, and checks the result in a bounded, evidence-backed pass.

## When to use

- Building a new screen, page or flow, or replacing a tired look.
- Reviewing or improving an existing interface: critique, audit, polish, declutter, make bolder or quieter.
- Making a UI production-ready: edge cases, errors, languages, performance, motion.
- Writing or extracting design tokens, DESIGN.md, PRODUCT.md or a behaviour spec.

## When not to use

- Charts, graphs and the data encodings inside a dashboard: use `dataviz` (this skill still owns the dashboard's layout and shell).
- A formal WCAG conformance report with evidence per criterion: use `accessibility-audit`.
- Slowness that starts on the server, in queries or in the network path: use `performance-investigation`.
- End-to-end test passes of an app's behaviour: use `qa-tester`.

## Three commitments

1. **Finish the scope.** Deliver every part of the request in this turn. Stop only for assets the user must supply (logos, licensed images, real copy), and list them in the report. Half-done design work gets judged as the final design.
2. **Fit, do not decorate.** The target is a design that could only belong to this product, its users and its content. Distinctiveness that ignores the task is a failure, not a style.
3. **Check in bounded rounds.** Build completely, inspect once in a single batched round, fix everything found in one batch, confirm with at most one more round, and stop. An attended user may ask for another round. Open-ended self-review burns the user's budget and does worse than a separate review would.

## Before the first edit

1. Read `PRODUCT.md` (who the users are, what the product promises, what it must never look like) and `DESIGN.md` (the visual system) if present. If either is missing, say so and work from what the code shows; do not invent product facts.
2. Look at what exists: representative code, tokens, components, assets, and a rendered view if a browser tool is available. If the app cannot run, use committed screenshot or visual-regression fixtures, after checking they still match the current styles.
3. Open the playbook reference for the request (table below). Before any UI edit, however small, read [craft-floor](references/craft-floor.md) and [layout-rules](references/layout-rules.md). Planning-only work can skip them.
4. For refinement work, record the current design tokens so drift is visible later: `python3 <skill-dir>/scripts/ui_lint.py --save-baseline <scratch>/tokens.json <source-folder>`, where `<skill-dir>` is this skill's folder and `<scratch>` is outside the project.

## Decisions that outrank taste

- **The brief wins.** A requested era, material, typeface or palette is honoured even where a general warning would advise against it. Steering a clear brief towards your own preference is a failure.
- **Refining keeps; redesigning replaces.** A refinement keeps the existing identity, behaviour, copy and anything outside scope; ask before changing factual copy or adding claims. A redesign keeps product truth, content, function and platform conventions, treats the old look as evidence of what to move away from, and picks its new direction through [new-work](references/new-work.md). Never compromise by polishing the look you were asked to replace. Rewrite DESIGN.md only when asked; otherwise report that it is out of date and what would change.
- **No hate or militarist symbols as ornament.** A subject's history never licenses emblems of supremacist, genocidal or militarist movements (for example the Confederate battle flag, swastika variants, or imperial war flags) as motifs, badges or texture. Use the neutral visual language of that place or period instead. Content that documents such a symbol factually stays as it is.
- **A written spec beats a mock-up.** For multi-screen work or a shared flow, write the behaviour spec with [experience](references/experience.md) next to DESIGN.md. When the spec and a mock-up disagree, record the conflict and ask which one stands.
- **No DESIGN.md does not mean a blank slate.** The existing code and screens are visual evidence; new-work decides whether to keep, extend or replace them.

## Pick the surface mode

Choose the mode from the surface being worked on, not from the company: a developer tool's marketing page is Persuade, and a fashion label's help centre is Read.

| Mode | The visitor succeeds when they | Typical surfaces | Reference |
|---|---|---|---|
| Persuade | decide and act | landing, campaign, pricing | [mode-persuade](references/mode-persuade.md) |
| Operate | finish a task | app UI, dashboards, editors, admin, settings | [mode-operate](references/mode-operate.md), [operate](references/operate.md) |
| Read | understand something | docs, articles, guides, help, changelogs | [mode-read](references/mode-read.md) |
| Experience | take in the work itself | portfolios, galleries, showcases | [mode-persuade](references/mode-persuade.md) (covers both) |

## Playbooks

Run the one that matches the request. On native iOS or Android, use the platform variant where the playbook names one.

| Playbook | Kind | Purpose | Reference |
|---|---|---|---|
| `shape` | Build | Agree the brief before any code | [shape](references/shape.md) |
| `new-work` | Build | A new surface or a replacement visual direction | [new-work](references/new-work.md) |
| `init` | Build | Write PRODUCT.md from the product context | [init](references/init.md) |
| `document` | Build | Write DESIGN.md from the existing code | [document](references/document.md) |
| `experience` | Build | Write EXPERIENCE.md: states, flows, errors and interaction rules across screens | [experience](references/experience.md) |
| `extract` | Build | Pull reusable tokens and components into a system | [extract](references/extract.md) |
| `critique` | Evaluate | Design review with heuristic scoring and severities | [critique](references/critique.md); supporting: [cognitive load](references/critique-cognitive-load.md), [heuristics and severity](references/critique-heuristics.md), [personas](references/critique-personas.md) |
| `audit` | Evaluate | Technical checks: accessibility, performance, responsive | [audit](references/audit.md); native: [audit.native](references/audit.native.md) |
| `polish` | Refine | Final consistency pass before shipping | [polish](references/polish.md) |
| `bolder` | Refine | Give a timid design more conviction | [bolder](references/bolder.md) |
| `quieter` | Refine | Calm an overstimulating design | [quieter](references/quieter.md) |
| `distill` | Refine | Remove everything that is not essential | [distill](references/distill.md) |
| `harden` | Refine | Edge cases, errors, races, languages, stress data | [harden](references/harden.md) |
| `onboard` | Refine | First run, empty states, activation | [onboard](references/onboard.md) |
| `animate` | Enhance | Motion with a purpose | [animate](references/animate.md) |
| `colorize` | Enhance | Add deliberate colour to a monochrome UI | [colorize](references/colorize.md) |
| `typeset` | Enhance | Type hierarchy and font choice | [typeset](references/typeset.md) |
| `layout` | Enhance | Spacing, rhythm and hierarchy | [layout](references/layout.md) |
| `delight` | Enhance | Personality and memorable details | [delight](references/delight.md) |
| `overdrive` | Enhance | One ambitious, technically advanced move | [overdrive](references/overdrive.md) |
| `clarify` | Fix | Labels, UX copy and error messages | [clarify](references/clarify.md) |
| `adapt` | Fix | Devices, screen sizes and input methods | [adapt](references/adapt.md); native: [adapt.native](references/adapt.native.md) |
| `optimize` | Fix | Measure and fix front-end performance | [optimize](references/optimize.md) |

## Other references

The playbook files are linked in the table. Read these when their situation applies:

- [craft-floor](references/craft-floor.md): before every UI edit; the quality floor and the bans.
- [layout-rules](references/layout-rules.md): before every UI edit, and when reviewing structure, controls, forms or copy.
- [principles](references/principles.md): when a review should be argued from principles, or a direction needs justifying.
- [operate](references/operate.md): for depth on app screens, dashboards, settings and tools.
- [mode-persuade](references/mode-persuade.md), [mode-operate](references/mode-operate.md), [mode-read](references/mode-read.md): when writing directions or comps for that mode.
- [ios](references/ios.md) and [android](references/android.md): when the target is a native screen on that platform.
- [sources](references/sources.md): for the standards and documentation behind the rules.

## Routing a request

- **No playbook named, or "what should I do?":** look at the project, then suggest two or three playbooks by name with a one-line reason each (no DESIGN.md but plenty of code: `document`; a surface never reviewed: `critique`; open priority items from a recent critique: `polish`; one changed screen: `audit` or `polish` on those files). Run nothing until the user picks.
- **A playbook named or clearly implied:** open its reference and follow it, using the native variant on native platforms. If two playbooks fit equally, ask once.
- **A question about which playbook to use:** answer it with the playbook, the reason and what it would change; do not execute.
- **General design work:** a new surface or replacement look without PRODUCT.md goes through `init` and then `new-work`. A narrow refinement proceeds on the existing code, and `init` is offered afterwards.
- **Scope:** a single local change that follows existing patterns needs no spec; [experience](references/experience.md) explains when one is worth writing.
- **Standing documents:** never rewrite PRODUCT.md or DESIGN.md as a side effect. Report stale or conflicting entries and update them when asked.

## Asking the user

- Ask only when the answer changes the work. Use your agent's structured question tool if it has one; otherwise ask one consolidated question in chat.
- "Bolder" or "safer" said during a direction discussion usually steers the direction; it is not a request for the `bolder` or `harden` playbook. Confirm if unclear.
- Make the final claim match what was checked. "The three listed fixes are resolved" is supportable after a targeted review; "no issues remain" needs a review of the whole surface.

## Checking the work

1. **Lint the changed source.** Run [`scripts/ui_lint.py`](scripts/ui_lint.py) as `python3 <skill-dir>/scripts/ui_lint.py <changed files or folder>` after editing markup or styles and before the visual round. It reports, by file and line, removed focus outlines with no `:focus-visible` replacement, click handlers on non-interactive elements, positive `tabindex`, `transition: all`, moving animation in a stylesheet with no `prefers-reduced-motion` query, and `<img>` without dimensions. Add `--baseline <scratch>/tokens.json` (saved in step 4 of "Before the first edit") to list new font families, radii and motion times; each is either a deliberate token change or drift to fix. Exit code 0 means clean, 1 findings, 2 a usage error. Fix real findings; suppress a wrong one with a `ui-lint: ignore <rule>` comment and say why. A clean run is a floor, not a design verdict.
2. **One batched visual round.** Desktop and mobile on the web, or the shipped device classes on native. With a browser tool, save screenshots to a review folder inside the project (for example `review/screenshots/`) and name it in the report; without one, say no render was checked and review the code instead.
3. **Let motion settle** (or disable entrance animation) before capturing, so nothing looks missing because it had not faded in yet.
4. **Open every screenshot** and confirm it shows what its filename claims: no blank or half-loaded frames, no wrong section under the right name.
5. **Fix in one batch, confirm with at most one more round, then stop.**

## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
