# Experience spec

Load this for multi-screen work, shared flows, or any build that several people or sessions will follow. It writes EXPERIENCE.md beside DESIGN.md. It does not replace the visual system, and it does not pick a direction; the brief and the committed visual world still decide how things look.

## Is a spec worth writing?

| Scope | Write EXPERIENCE.md? |
|---|---|
| One clear local change that follows existing patterns | No. Note the states in the change description. |
| One screen with known states | Optional. Keep the states in the screen's section of an existing spec, if there is one. |
| Several related screens or flows that share components | Yes. |
| Many people or sessions building against the same screens | Yes, and record the shared decisions with stable IDs. |
| A regulated, high-risk, or governed initiative | Yes. Follow the initiative's own review and sign-off process. |

## Two documents, two jobs

- **DESIGN.md** says how the product looks: tokens, type, spacing, radii, elevation, and the visual rules of each component.
- **EXPERIENCE.md** says how the product behaves: structure, navigation, per-screen states, interactions, errors, accessibility requirements, and key flows.

When a design system already exists, DESIGN.md points at its tokens and records only the additions. EXPERIENCE.md records only the deviations from platform defaults; the required sections still apply to every screen it covers.

## Precedence

Mockups illustrate; the written spec decides. When a mockup conflicts with EXPERIENCE.md, record the conflict, and ask the user which one stands rather than silently following either. The same applies to DESIGN.md.

## EXPERIENCE.md structure

1. **Purpose and users.** One paragraph, linked to PRODUCT.md where it exists.
2. **Screen inventory.** For each screen: name, entry point, purpose, and primary action, in one line each.
3. **States per screen.** Loading, empty, partial, error, success, and offline where the product can go offline. For each state, write what the user sees and the next action available to them.
4. **Interactions.** For each control: what triggers it, what changes, what feedback appears, and how the user cancels or undoes it.
5. **Key flows.** Numbered steps, decision points, the exits, and the failure path of each flow.
6. **Errors and recovery.** Say what happened, why when it is known, and how to fix it. Field errors appear under their field. Destructive actions confirm first or offer undo. A message that only says something went wrong is not acceptable.
7. **Accessibility requirements.** The keyboard path and focus order, accessible names for controls, how asynchronous results are announced, contrast targets (taken from DESIGN.md), and the reduced-motion behaviour.
8. **Copy rules.** The terms the product uses, the naming pattern for controls (a verb and an object), and what the product never claims without evidence.
9. **Open questions and decisions.** Each decision gets a stable ID, a date, and an owner, so screens and tickets can cite it.

## Writing it

- Write the states before the layouts. A layout that has no empty or error state is not finished.
- Each state has an entry condition, a visible result, and an exit.
- Keep it short: one page per flow, with links rather than repeated text.
- Record only decisions that two builders could otherwise make differently. Leave implementation detail to the people building it.

## Check before handing off

- Every screen in the inventory has its loading, empty and error states, or says why one does not apply.
- Every control has feedback and an exit.
- Every flow has a failure path.
- Every requirement can be tested by someone who has not read the design thinking behind it.
- No assumption about a specific vendor, tool, or brand appears unless the product itself requires it.

## Hand-off

Tell the user what EXPERIENCE.md records, which decisions remain open, and which screens the spec does not yet cover. Implementation work should read EXPERIENCE.md beside the task it implements.
