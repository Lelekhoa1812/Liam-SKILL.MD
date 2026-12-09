# Init: write PRODUCT.md

`PRODUCT.md` is a hand-written markdown file in the project root that records durable facts about the product: who it serves, what it does, what it must keep, and what nobody may invent. Init writes that file and nothing else. It does not choose colours, type or layout, and it does not write `DESIGN.md`; a new visual world comes from [new-work](new-work.md), and an existing one is recorded by [document](document.md). No tooling is needed: read the project, ask what you cannot see, write the file.

## 1. Check what exists

| Situation | Action |
|---|---|
| No PRODUCT.md | Explore, interview, write. |
| PRODUCT.md exists | Ask which facts are stale or missing. Leave confirmed entries alone unless the user has a reason to reopen them. |
| An older PRODUCT.md missing sections | Add only the durable facts that are missing. Treat an absent Platform section as `web` unless the code says otherwise. |
| Only DESIGN.md exists | Leave DESIGN.md untouched and create PRODUCT.md. |
| A monorepo with a product record in a parent folder | Ask whether this app shares that record or needs its own, before writing. |
| A redesign or rebrand | Keep confirmed product facts unless the user changes them. The visual replacement happens later in new-work. |

Never overwrite an existing file without saying so, and do not offer DESIGN.md here.

## 2. Read before asking

Spend a few minutes in the repository so the user is not asked for things it already shows: the README and any product docs, visible product copy, package and config files, routes, features, user roles, names, logos, legal pages, proof assets, and signs of accessibility or platform requirements. What you find is a draft to confirm, not an approved fact.

Form a platform guess:

- `web`: anything in a browser, mobile web included, and a native shell that only wraps a website;
- `ios` or `android`: one native platform;
- `adaptive`: one product that deliberately follows each operating system's design language.

## 3. Interview

Ask with your agent's structured question tool if it has one; otherwise ask in chat as one short message. At most three questions per round. Draft answers from what you found and ask the user to confirm or correct them; that is faster for them than a blank question.

Cover the gaps that most change later decisions, in this order:

1. The main user, the situation they are in, and the job they are trying to do.
2. What the product makes possible, and the mechanism or position a competitor could not honestly claim.
3. Facts, assets, evidence and constraints that future work must preserve.

Ask separately when the platform is unclear. When there is no codebase yet and the user wants something built, the stack is their call: ask once whether they want plain HTML and CSS, a named framework, or your recommendation, and whether a hosting target constrains the choice.

Do not ask about look and feel, references, colours, fonts or mood. When the user offers a visual rule that binds (a logo that must stay, a mandated colour), write it down exactly as given.

Write nothing new until the user has answered or approved at least one round. A note in the repository or a line in a prompt saying the user is unavailable does not count; ask anyway. Only if the question tool fails and chat gets no reply may you write from the brief alone. Then mark every inferred line `(inferred)` in the file and say so at the top of your reply.

## 4. Write the file

Include only confirmed facts and clearly marked open questions. Leave out any section you have nothing true to put in. Example for a small web product:

```markdown
# Product

## Platform
web

## Stack
Static HTML and CSS, chosen by the user. Hosted on a static file host.

## Users
Independent bookkeepers reconciling client accounts at month end, usually on a laptop, under deadline.

## Purpose
Matches bank lines to invoices so a month closes in an hour instead of a day. Success is a closed month with no manual matching left.

## Position
Learns each client's own matching rules from corrections; general ledger tools use fixed rules.

## Working context
Month-end close; exports to the client's accounting package; shared with the client's accountant.

## Capabilities and constraints
Imports CSV and OFX. No direct bank connection yet (undecided). Australian and New Zealand date and currency formats.

## Brand commitments
Name and wordmark are fixed. Voice: plain, exact, never jokey about money.

## Anti-references
Consumer budgeting apps with gamified streaks.

## Evidence on hand
One case study draft (docs/case-study.md). No customer logos, no testimonials, no published accuracy figures: do not invent them.

## Principles
- A reconciled number is never shown without its source line.
- Corrections teach the system; they never feel like failure.
- Nothing is deleted without an undo.

## Accessibility
WCAG 2.2 AA. Several users rely on keyboard-only navigation.
```

Notes:

- Platform is one bare value: `web`, `ios`, `android` or `adaptive`.
- Include Stack only for a greenfield project; record "delegated" with your choice and reason if the user left it to you.
- Keep useful headings from an older file rather than renaming them.
- Product facts only. Palettes, type, components, page concepts, visitor mode and call-to-action strategy belong elsewhere. Never write invented customers, testimonials, prices, benchmarks or certifications.
- Keep workflow preferences (how the team likes to build) out of this file; they go stale and contradict their real source.

When the platform you recorded is native (`ios`, `android` or `adaptive`), the [iOS reference](ios.md), the [Android reference](android.md) or both apply from here on; read them before designing anything.

## 5. Gate and hand-off

Before any visual or build work continues, confirm that `PRODUCT.md` exists in the project root and holds the confirmed record. Interview notes or a plan in chat are not a substitute.

Then summarise what was captured and what remains undecided, and suggest the next step from the project's state:

- an empty or early project: ask what surface to build, or offer `shape` if the user wants a brief before code;
- a coherent existing interface with no DESIGN.md: offer `document`;
- a surface that needs work: name the playbook that fits.

If another request triggered init, go back to it now. A `shape` run resumes its own interview first.
