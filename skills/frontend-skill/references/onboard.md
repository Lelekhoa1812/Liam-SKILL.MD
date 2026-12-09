# Onboard

This playbook designs the first-run experience, feature introductions and empty states. Its goal is activation: the person reaches the first outcome that proves the product is worth their time, as early as possible. Teaching the whole product is not the goal.

## Contents

- [Before designing: three facts](#before-designing-three-facts)
- [Rules](#rules)
- [First run](#first-run)
- [Introducing a feature later](#introducing-a-feature-later)
- [Tours and checklists](#tours-and-checklists)
- [Empty states](#empty-states)
- [Remembering what was seen](#remembering-what-was-seen)
- [Measure and verify](#measure-and-verify)

## Before designing: three facts

Find these in PRODUCT.md, the project's analytics or the user's brief. If one is missing, ask; guessing it produces onboarding for the wrong person.

1. **The activation moment.** The specific first outcome that predicts people stay: the first report generated, the first teammate invited, the first payment received. Name it as an event that can be measured.
2. **Who arrives.** Their experience with this kind of product, why they came (chose it, or were told to use it), and how much time they will give on day one.
3. **The shortest path.** The fewest steps from landing to the activation moment with the current product. Write it down as a numbered list before changing anything; it is the baseline every proposal must beat.

## Rules

Each rule carries its reason so it can be applied to cases this file does not list.

- **Do the real thing, not a rehearsal.** The first-run flow uses the real product with real or sample data, not a separate tutorial mode. Skills learnt in a sandbox often fail to transfer, and a sandbox doubles the maintenance.
- **Value before commitment.** Show something useful before asking for an account, payment details or a long profile. Each request before value loses people who have not yet decided the product is worth it.
- **Ask only for what changes the first experience.** A setup question earns its place only if the answer changes what the person sees next. Defer the rest to settings or later prompts.
- **One concept at a time, at the moment it is needed.** Introduce a feature when the person reaches the point where it helps, not in a front-loaded list. Explanation without a use for it is forgotten.
- **Always skippable, never blocking.** Every guided step has a visible way out, and skipping does not lock the person out of the product. Experienced users and returning users resent being walked through what they know.
- **Respect the reader.** Explain what is not obvious and stop. Narrating that a button labelled Save saves is patronising and trains people to skip all hints.
- **Same quality floor as the rest of the product.** Onboarding overlays need focus management, keyboard access, readable contrast and a close control, like any other dialog.

## First run

Design the sequence from the activation moment backwards:

1. **Arrival.** One sentence of what the product does for this person and one primary action. No feature list.
2. **Minimal setup.** Only the inputs needed for the first outcome. Offer sensible defaults and sample data so setup can be skipped.
3. **First outcome.** Get the person to the activation moment, with the product doing as much of the work as possible (templates, imports, prefilled examples).
4. **Acknowledge it.** Mark the moment plainly ("Your first invoice is ready to send") and show the next most useful step.
5. **Hand over.** Remove scaffolding once activation happens. Remaining features are introduced in context, later.

Account creation, permissions (notifications, location, contacts) and billing go as late as the product allows, and each is asked for at the moment its benefit is visible. A notification prompt shown when the person schedules their first reminder gets accepted far more often than one shown on arrival.

## Introducing a feature later

| Method | Use when | Avoid when |
|---|---|---|
| Inline hint next to the control | The feature is near where the person already works. | The hint would cover content they need. |
| Badge or "new" marker | A new feature lives in an existing menu or toolbar. | Several are shown at once; badges stop meaning anything. |
| Empty-state prompt | The feature is the natural next step from a blank area. | The area is rarely seen. |
| Short announcement panel | A change alters how an existing task works. | The change is minor; a hint is enough. |
| Triggered suggestion | Behaviour shows the feature would help (for example, a repeated manual action). | The trigger fires often; it becomes nagging. |

Show at most one introduction per screen at a time, and never during an error or a time-critical task.

## Tours and checklists

Use a tour only when a screen's layout is genuinely unfamiliar and a few landmarks unlock it.

- Three to five steps. Each step points at one real element and says what it is for, not what it is called.
- Show progress ("2 of 4"), and give Back, Skip and Close on every step.
- Let the person click the highlighted element and continue the task; a tour that blocks the interface teaches less than one that lets them try.
- Restartable later from a help menu.

A setup checklist suits products where activation takes several separate actions (connect data, invite a colleague, set a schedule). Keep it to three to six items, mark items done automatically when the person does them anywhere in the product, make it dismissable, and remove it once complete.

## Empty states

An empty area is often the first thing a new user sees, so it does onboarding work. Every empty state answers three questions:

1. **What goes here?** "Invoices you create will appear here."
2. **Why would I want it?** One clause on the benefit, only if it is not obvious.
3. **What do I do now?** A primary action that fills the space, and where useful a secondary path such as importing or using sample data.

Distinguish the different kinds of empty, because each needs different words:

| Kind | Cause | Response |
|---|---|---|
| First use | Nothing created yet. | Explain and offer the creating action. |
| Cleared | The person finished or deleted everything. | Confirm the good state ("All caught up") without pushing more work. |
| No results | A search or filter matched nothing. | Show the active query and filters and offer to clear them. |
| No access | Permissions hide the content. | Say why and who can grant access. |
| Failed to load | A request errored. | Say what failed in plain words and offer retry. |

An illustration is optional; if used, it must not push the action below the fold on small screens.

## Remembering what was seen

- Record completion and dismissal per person, and per account when the product is shared, so onboarding never repeats after it is finished or dismissed.
- Store the state on the server when people sign in on several devices; local storage alone replays the tour on every new browser.
- Version announcements, so a new one can appear without resetting old dismissals.
- Returning users and users invited into an already set-up account should skip first-run setup entirely and see a short orientation instead.

## Measure and verify

Instrument these before and after the change, and compare against the baseline path:

- **Activation rate:** share of new people who reach the activation moment.
- **Time to activation:** median time or steps from arrival to that moment.
- **Drop-off by step:** where people leave the first-run flow.
- **Skip rate:** high skipping of a step usually means it is not worth its cost.
- **Seven-day return:** whether activated people come back.

Before handing off, walk the first run yourself as a new account at 360 px wide and with only the keyboard, and confirm every guided step can be skipped and closed. Then pass the surface to the `polish` playbook for the final pass.
