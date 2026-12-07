# Init: write PRODUCT.md

Init captures durable product truth in `PRODUCT.md`, a plain markdown file in the project root that you write by hand. It does not invent a visual world and does not write `DESIGN.md`. The [new-work](new-work.md) playbook creates or expands `DESIGN.md`, and the document playbook records an existing one. Nothing here needs tooling: you read the project, ask the user what you cannot infer, and write the file.

## Step 1: Load current state

Check whether `PRODUCT.md` already exists in the project root. In a monorepo where a parent folder already holds a product record, confirm with the user whether this app shares that record or needs its own before writing anything.

- **No PRODUCT.md:** explore, interview, and write it.
- **PRODUCT.md exists:** ask what product knowledge is stale or missing; do not reopen confirmed fields without a reason.
- **Legacy PRODUCT.md:** add only durable missing facts. A missing `## Platform` section means `web` unless evidence says otherwise.
- **Only DESIGN.md exists:** leave it untouched and create PRODUCT.md.
- **Redesign or rebrand request:** preserve confirmed product truth unless the user changes it. Visual replacement happens later, in the new-work playbook, not here.

Never silently overwrite an existing file, and never offer DESIGN.md during init. If another request invoked init, finish PRODUCT.md and then resume that request. New visual work continues in the new-work playbook. The shape playbook resumes its own task interview first.

## Step 2: Explore the project

Before asking, scan enough to avoid making the user repeat facts you can already see:

- product docs, the README, and product copy;
- package and config files, and the app's boundaries;
- features, workflows, routes, and roles;
- names, logos, legal and proof assets, and brand commitments;
- platform and accessibility signals.

Treat repository evidence as a hypothesis, not user approval. Note visual maturity without documenting, extending, or replacing the visual world.

Form a platform hypothesis: `web`, `ios`, `android`, or `adaptive` (one product that genuinely adapts its design language per OS). Mobile web remains `web`. A native wrapper around a website does not make its design language native.

## Step 3: Interview for product truth

Ask the user directly to clarify what you cannot infer. Ask only about material gaps that the repository and the original request do not answer with strong evidence. Confirm inferences rather than asking open questions you could draft yourself.

Use your agent's structured question tool (for example AskUserQuestion in Claude Code or AskQuestion in Cursor); if none, ask in chat. Keep each round to at most three focused questions, and require one real answer or approval round before writing a new PRODUCT.md.

Probe once with the real first round before concluding that nobody can answer. A note in the project, or a claim in a prompt that the user is unavailable, proves nothing about this session. Only if the question tool errors or times out, and the user cannot be reached in chat either, may you infer from the explicit brief. Then label every inferred fact in PRODUCT.md, and say in your first reply that you did so.

Start with the unknowns that most change future product decisions:

1. Who is the primary user, in what situation, and what job are they doing?
2. What does the product make possible, and what is its meaningfully different mechanism or position?
3. What durable constraints, assets, evidence, or product facts must future work preserve?

Confirm the platform separately when it is ambiguous. When the project has no framework or scaffold and the request implies building, the stack is a user decision, not yours. Ask once whether they want plain static HTML and CSS, a specific framework, or your recommendation, plus any deploy target that constrains the answer. Record the outcome under `## Stack`, including "delegated" when they leave the choice to you, so later work knows the choice was offered.

Add a round only for a material audience, brand commitment, evidence, or accessibility gap. Record undecided facts instead of inventing them.

Do not ask for an aesthetic direction, emotional feel, visual references, colours, typography, or style during init. If the user volunteers a binding visual constraint, record it without expanding it.

### What belongs here

- users, jobs, workflows, purpose, success, positioning, and operating context;
- capabilities, constraints, terminology, evidence, platform, and accessibility;
- confirmed voice, assets, and brand commitments.

### What does not belong here

- visual worlds, palettes, typography, components, or page concepts;
- visitor mode, narrative, call-to-action and proof sequence, or other surface strategy;
- invented testimonials, customers, benchmarks, pricing, licensing, or deployment claims;
- a requirement to decide every optional field.

## Step 4: Write PRODUCT.md

Write only confirmed facts and explicitly marked open decisions. Omit irrelevant sections rather than filling them with generic prose. Use this layout, as plain markdown:

```markdown
# Product

## Platform

web

## Stack
[Greenfield only: the user's answer to the stack question, e.g. "static HTML/CSS", "Astro", or "delegated: <what you chose and why>". Omit the section when an existing codebase already answers it.]

## Users
[Primary users, their situation, and job. Add other audiences only when confirmed.]

## Product Purpose
[What the product does, why it exists, and what success means.]

## Positioning
[The product mechanism or claim a neighbouring product could not truthfully copy.]

## Operating Context
[Workflows, environments, tools, documents, materials, and rituals that are factual parts of using or evaluating the product.]

## Capabilities and Constraints
[Confirmed functionality, technical constraints, terminology, and explicitly undecided product facts.]

## Brand Commitments
[Existing name, voice, assets, personality, identity constraints, and references the user explicitly made binding. Omit when none exist.]

## Evidence on Hand
[Real content, data, demonstrations, testimonials, case studies, press, or assets, with paths where applicable. State absences that future work must not fabricate.]

## Product Principles
[Three to five durable strategic principles derived from confirmed answers; no visual recipes.]

## Accessibility & Inclusion
[Known user needs or required standard. Omit when no product-specific requirement was established.]
```

Notes on the layout:

- Platform is the bare value `web`, `ios`, `android`, or `adaptive`.
- Preserve useful legacy headings.
- A new file goes at `PROJECT_ROOT/PRODUCT.md`. Otherwise update the existing file in place.
- Write it before any visual-world or surface-concept work.
- When the platform you just recorded is `ios`, `android`, or `adaptive`, read the native reference, [ios.md](ios.md), [android.md](android.md), or both, before any design work. On a project that had no PRODUCT.md, the platform was unknown until this interview, so this is the point where the reference applies.

### Completion gate

Before loading the new-work playbook or resuming shape or build work, verify that `PRODUCT.md` exists in the project root and contains the confirmed product record. If the file is absent, init is incomplete. Do not substitute interview notes, a planning packet, or later design prose for the file.

## Step 5: Keep workflow settings out of PRODUCT.md

Workflow preferences, such as how a team likes new surfaces built, are not product truth. Keep them out of PRODUCT.md, so a second copy never outlives the setting it describes.

## Step 6: Wrap up or resume

Summarise what was captured and what is deliberately undecided. Do not offer DESIGN.md merely because it is missing.

Recommend the next action from the actual project state:

- **Empty or early project:** ask naturally for the surface to be built, or use the shape playbook when the user wants a confirmed brief without implementation. The new-work playbook establishes a visual world only when the requested work needs one.
- **Existing coherent interface without DESIGN.md:** the document playbook, if the user wants the current system recorded independently of a new build.
- **Existing surface needing work:** name the most relevant playbook for that work.

If init was invoked by another request, resume that request once PRODUCT.md is complete. New-work owns later visual decisions.
