---
name: frontend-skill
description: "Designs, redesigns, critiques, audits, polishes or animates a frontend: websites, landing pages, dashboards, app UI, components, forms, settings, onboarding, empty states, and design tokens or design systems (PRODUCT.md, DESIGN.md). Covers visual hierarchy, layout, spacing, typography, colour, motion, responsive behaviour, accessibility, UX copy, error states and behaviour specs, and making a bland design bolder or a loud one quieter. Trigger on \"redesign this page\", \"critique this screen\", \"make this dashboard less cluttered\", \"polish before launch\", \"add animation\", \"extract tokens\", \"write a design system\", and on any request to improve how a web or app interface looks or works. Not for backend-only or non-UI tasks."
license: Apache-2.0
---

# Frontend design

This skill turns frontend work into deliberate design. The outcome is an interface that is distinctive, production-grade and fitted to its product, with its craft checked rather than assumed. It works through named playbooks (critique, audit, polish and so on) that share one set of principles and one quality floor, so a request to change a screen gets the same standard as a request to build a new one.

Core principles:
- Go all out. No hedging, no shortcuts. The deliverable must be complete, except for assets the user must provide.
- Dream big and bold, but never at the cost of the task. Distinct, beautiful and inspiring work is the target.
- Verify in bounded passes, not a loop, and the ceiling covers the whole cycle: screenshots, defect scans, micro-edits and rebuilds alike. Build fully, inspect once with a batched round (desktop and mobile together on the web; the shipped device classes on a native platform), fix everything it shows in one batch, confirm with at most one more round (an attended user may fund another), and stop polishing. Open-ended self-checking spends the user's budget doing worse what a separate review does better.

## Setup

1. Read the project's `PRODUCT.md` (product truth: users, purpose, brand commitments, anti-references) and `DESIGN.md` (durable visual system) if they exist. If either is missing, say so and carry on with what the code shows. Do not invent context that is not there.
2. Inspect the target and the incumbent visual truth before editing: the representative code, tokens, components, assets and, if a browser tool is available, a rendered view. When the app cannot run, use committed visual-regression goldens or screenshot fixtures if they exist, and check them against the current tokens, CSS and components before trusting them.
3. Load the request's playbook from the table below, then read [craft-floor](references/craft-floor.md) immediately before any UI edit, including small refinements. Skip it for planning-only work.

## How to design

- **The brief wins.** Honour pinned aesthetics, eras, materials, fonts and palettes, even when they conflict with a saturated-pattern warning. Redirecting a clear brief toward your own taste is a failure.
- **Refinement preserves; redesign replaces.** Refinement keeps the incumbent identity, behaviour, copy and everything outside scope. Ask before replacing factual copy or adding claims. Redesign keeps product truth, content, function, native affordances and constraints, but treats the old look as evidence and as an anti-reference. Choose a replacement world through [new-work](references/new-work.md) and replace DESIGN.md when the work is finished. Never split the difference by polishing the discarded look.
- **Loaded symbols stay out of the decoration.** A subject's world does not license emblems tied to militarism, supremacy or hate movements as motifs, badges or ornament, such as the Rising Sun flag's rays, the Confederate battle flag, or Nazi-era insignia and their stylised variants. Reach for that world's neutral forms instead. Content that documents such a symbol as fact stays as it is.
- **Spec before screens.** For several screens or a shared flow, write the behaviour spec ([experience](references/experience.md)) beside DESIGN.md. A written spec outranks a mockup: where they conflict, record the conflict and ask the user which one stands.
- **Visual authority is evidence, not a filename.** A missing DESIGN.md alone does not make a project greenfield. New-work decides whether to preserve, expand or replace the incumbent world.

## Modes

The mode names what the visitor's success looks like on this surface. Choose it from the requested surface, not the product: a tool's landing page is still Persuade, a fashion house's documentation is still Read, and a docs index is Read rather than Persuade.

- **Persuade:** the visitor decides and acts; design is the product. Landing pages, marketing, campaigns, pricing. Earn attention and action. Ship real imagery when the brief needs it, and follow the committed world rather than category habit. See [mode-persuade](references/mode-persuade.md).
- **Operate:** the visitor completes a task. App UI, dashboards, editors, admin, settings, tools. Scanability, consistency, native expectations and the real usage scene outrank expression. Brand lives in precise details. See [mode-operate](references/mode-operate.md) and [operate](references/operate.md).
- **Read:** the visitor understands something. Docs, articles, guides, help, changelogs. Structure for comprehension, then make the reading experience worth staying in. See [mode-read](references/mode-read.md).
- **Experience:** the visitor is inside the work itself. Portfolios, galleries, showcases. Let the artifact lead from the first viewport; the interface recedes. See [mode-persuade](references/mode-persuade.md), which covers Experience alongside Persuade.

## Playbooks

Each playbook is a reference file. Run the one that matches the request; for a native iOS or Android screen, use the platform reference where the playbook names it.

| Playbook | Category | What it does | Reference |
|---|---|---|---|
| `shape` | Build | Plan the UX and UI before writing code | [shape](references/shape.md) |
| `new-work` | Build | New surface or replacement visual world | [new-work](references/new-work.md) |
| `init` | Build | Write PRODUCT.md by hand from the product context | [init](references/init.md) |
| `document` | Build | Write DESIGN.md from the existing code | [document](references/document.md) |
| `experience` | Build | Write EXPERIENCE.md: screen states, flows, errors and interaction behaviour for multi-screen work | [experience](references/experience.md) |
| `extract` | Build | Pull reusable tokens and components into a design system | [extract](references/extract.md) |
| `critique` | Evaluate | UX design review with heuristic scoring | [critique](references/critique.md) |
| `audit` | Evaluate | Technical quality checks: accessibility, performance, responsive | [audit](references/audit.md); native: [audit.native](references/audit.native.md) |
| `polish` | Refine | Final quality pass before shipping | [polish](references/polish.md) |
| `bolder` | Refine | Amplify safe or bland designs | [bolder](references/bolder.md) |
| `quieter` | Refine | Tone down aggressive or overstimulating designs | [quieter](references/quieter.md) |
| `distill` | Refine | Strip to essence and remove complexity | [distill](references/distill.md) |
| `harden` | Refine | Production-ready: errors, i18n, edge cases | [harden](references/harden.md) |
| `onboard` | Refine | First-run flows, empty states, activation | [onboard](references/onboard.md) |
| `animate` | Enhance | Purposeful animation and motion | [animate](references/animate.md) |
| `colorize` | Enhance | Add strategic colour to monochromatic UIs | [colorize](references/colorize.md) |
| `typeset` | Enhance | Typography hierarchy and fonts | [typeset](references/typeset.md) |
| `layout` | Enhance | Spacing, rhythm and visual hierarchy | [layout](references/layout.md) |
| `delight` | Enhance | Personality and memorable touches | [delight](references/delight.md) |
| `overdrive` | Enhance | Push past conventional limits | [overdrive](references/overdrive.md) |
| `clarify` | Fix | UX copy, labels and error messages | [clarify](references/clarify.md) |
| `adapt` | Fix | Different devices and screen sizes | [adapt](references/adapt.md); native: [adapt.native](references/adapt.native.md) |
| `optimize` | Fix | Diagnose and fix UI performance | [optimize](references/optimize.md) |

### Reference index

Read each reference when its situation applies. Files not listed here are loaded only by the playbook that names them.

- [craft-floor](references/craft-floor.md): read before any UI edit. Quality checks, absolute bans and the reflexes automated checks do not catch.
- [new-work](references/new-work.md): read for a new surface, a replacement visual world, or any whole-page decision.
- [init](references/init.md): read when PRODUCT.md is missing or needs to be written from scratch.
- [document](references/document.md): read when DESIGN.md is missing, or when the design system must be captured from code.
- [experience](references/experience.md): read for multi-screen work or shared flows, before writing the states and flows that EXPERIENCE.md records.
- [layout-rules](references/layout-rules.md): read before any UI edit and when reviewing page structure, controls, forms or copy.
- [principles](references/principles.md): read for a principles-based review or to justify a direction.
- [sources](references/sources.md): read to see what this package was revised from and the licence position of each source.
- [shape](references/shape.md): read before planning a feature's UX and UI.
- [extract](references/extract.md): read when turning repeated values or components into tokens or shared components.
- [critique](references/critique.md): read for a design review with heuristic scoring and personas.
- [audit](references/audit.md): read for accessibility, performance and responsive checks on web code.
- [audit.native](references/audit.native.md): read for a code-level audit of an iOS, Android or cross-platform app.
- [polish](references/polish.md): read for the final pass before shipping, or to close a critique's priority items.
- [bolder](references/bolder.md): read when a design is safe, bland or lacking a point of view.
- [quieter](references/quieter.md): read when a design is loud, aggressive or overstimulating.
- [distill](references/distill.md): read when a screen has too many elements or features competing.
- [harden](references/harden.md): read to make a screen survive real content, errors, languages and edge cases.
- [onboard](references/onboard.md): read for first-run flows, empty states and activation.
- [animate](references/animate.md): read when adding or reviewing motion.
- [colorize](references/colorize.md): read when a monochrome interface needs a colour strategy.
- [typeset](references/typeset.md): read when type hierarchy, font choice or text rhythm needs work.
- [layout](references/layout.md): read when spacing, alignment or visual hierarchy needs work.
- [delight](references/delight.md): read when a product should feel more personal or memorable, without clutter.
- [overdrive](references/overdrive.md): read when the brief asks for technically ambitious effects.
- [clarify](references/clarify.md): read when copy, labels, errors or instructions are unclear.
- [adapt](references/adapt.md): read when a design must work across devices, screen sizes or input methods.
- [adapt.native](references/adapt.native.md): read when adapting a design to native platform conventions.
- [optimize](references/optimize.md): read when the interface is slow, janky or heavy.
- [operate](references/operate.md): read for depth on Operate surfaces (app UI, dashboards, settings, tools), including Read-surface typography and consistency rules.
- [mode-persuade](references/mode-persuade.md): read for directions and comps on Persuade and Experience surfaces.
- [mode-operate](references/mode-operate.md): read for directions and comps on Operate surfaces.
- [mode-read](references/mode-read.md): read for directions and comps on Read surfaces.
- [ios](references/ios.md): read when the target is an iOS screen or app.
- [android](references/android.md): read when the target is an Android screen or app.

## Routing

- **No argument, or "what should I do?":** look at what exists, then suggest two or three playbooks with the exact name to run and a one-line reason. Examples: no DESIGN.md but existing code, so `document`; a surface never critiqued, so `critique`; a recent critique with open priority items, so `polish`; one changed surface, so scope `audit` or `polish` to those files. Never run a playbook without the user's confirmation.
- **Explicit or clearly implied request to run a playbook:** load its reference and follow it, using the native variant on native platforms. Ask once if two playbooks fit.
- **Workflow or playbook-choice question:** answer it without executing anything. Suggest the playbook, its reason and what it would change.
- **Anything else:** treat it as general design work. A missing PRODUCT.md routes a new surface or replacement world through `init`, then `new-work`. A narrow refinement of existing code proceeds on the incumbent implementation, and `init` is offered afterwards rather than required first.
- **Scope:** a single clear local change that follows existing patterns needs no spec. Use [experience](references/experience.md) to decide.
- **Standing documents:** do not rewrite PRODUCT.md or DESIGN.md as a side effect of a design task. Report stale or conflicting entries, and update them when the user asks.

## Working with the user

- Ask the user only when the answer changes the work. When a decision belongs to the user, use your agent's structured question tool; if none is available, ask one consolidated question in chat.
- A user who says "bolder" or "safer" during a direction discussion is steering the design, not asking for the bolder or harden playbook. Confirm which is meant when it is unclear.
- Give the final verdict at the scope it was actually checked. "The three listed fixes are resolved" is a claim a review supports; "no issues remain" is not, unless the whole surface was reviewed.

## Verification

- Inspect the target sizes in one batched round: desktop and mobile on the web, or the platform's device classes on native. If a browser tool is available, capture screenshots into the project's review folder; if not, say that no render was checked and review the code instead.
- Settle or disable entrance animation before capturing, so an element hidden by timing does not look missing.
- Open every screenshot once and confirm it shows what its name claims: no blank or half-loaded states, and no wrong section behind the right filename.
- Fix what the round shows in one batch, confirm with at most one more round, then stop.

## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
