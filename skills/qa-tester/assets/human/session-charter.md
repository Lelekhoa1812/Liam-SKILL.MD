# Session charter: <charter id and name>

A session-based exploratory test charter. Fill it in and give one to each tester or pair. Session-based testing time-boxes exploration with a charter, notes and a debrief (ISTQB CTFL v4.0.1 section 4.4.2). The sheet layout below is this skill's own template.

## Template

**Mission:** Explore `<area or feature>` with `<resources: accounts, data, device, persona, tools>` to discover `<information: risks, problems, questions>`.

**Areas:** `<screens, flows, features in scope>`

**Out of scope:** `<what to leave alone>`

**Persona or lens (optional):** `<for example keyboard only, low vision with zoom, slow network, non-native speaker>`. This is a real person's way of working, or a lens. It is not a claim about all users.

**Environment:** `<target-url>`, build `<build>`, account tag `<qa-bash-NN>`

**Timebox:** `<minutes>` (about 60 to 90 is a common choice; split the charter if it overruns)

**Oracles to consider (FEW HICCUPPS):** For each problem, name which one it breaks. The product should be consistent with:

| Oracle | Ask |
|---|---|
| History | Is it consistent with past versions? |
| Image | Is it consistent with the image or brand the organisation wants to project? |
| Claims | Is it consistent with what important people have said, in writing or speech (specs, help text, marketing)? |
| Comparable products | Is it consistent with siblings, competitors, or products handling the same data? |
| User desires | Is it consistent with what reasonable users might want? |
| Product | Is it consistent with comparable elements within this same product? |
| Purpose | Is it consistent with the explicit and implicit uses of the product? |
| Statutes and standards | Is it consistent with laws, regulations and standards, for example WCAG 2.2? |

Source: Bolton, "FEW HICCUPPS", DevelopSense, 2012 (edited to 2017). The HICCUPPS part is the verified list. Bolton's full list starts with a "FEW" prefix of further oracles; the research did not record those, so read the post if you want them (unverified here).

### Session notes (fill during the session)

| Time | Tried | Observed |
|---|---|---|
| | | |

Keep what you did separate from what you think it means.

### Bugs

| Short title | Intake row or id | Oracle broken |
|---|---|---|
| | | |

### Issues (things that blocked you or the testing)

-

### Questions (things the spec or team must answer)

-

### Coverage

- Time on charter: `<minutes>`; off charter (leads you followed): `<minutes>`
- Not covered, and why: `<list>`

### Debrief checklist (5 to 10 minutes with the facilitator)

- [ ] What did you cover, and what did you not?
- [ ] What bugs did you find, and is each in the intake sheet with evidence?
- [ ] What blocked you (environment, data, spec, access)?
- [ ] What questions need an answer?
- [ ] What would you test next with more time?
- [ ] Did you see real personal data or anything dangerous? (If yes, tell the safety contact now.)
- [ ] Did you stay in scope and on test accounts?

## Example 1: checkout flow

**Charter id:** C-01 Checkout errors

**Mission:** Explore the checkout and payment step with a test card account on a phone to discover how failed, declined and interrupted payments are shown, and whether the order state stays correct.

**Areas:** Cart, address entry, payment (sandbox only), order confirmation, order history.

**Out of scope:** The real payment provider, promotion code generation, admin screens.

**Persona or lens:** Phone user on a slow mobile network.

**Environment:** `<target-url>`, build `<build>`, account tag `qa-bash-03`

**Timebox:** 60 minutes

**Prompts, not steps:**
- Use the sandbox's published test card numbers for success and decline. Do not use real cards.
- Go back, refresh and double-tap "Pay" at each step.
- Change the quantity or address after reaching payment.
- Lose the network during payment, then come back.
- Check the total, tax and shipping against what the page promised (Claims) and against the cart screen (Product).

**Oracles to lean on:** Claims (price promises, help text), Product (cart total versus payment total), Purpose (a customer must not be charged twice or left without an order), User desires (clear error messages).

## Example 2: onboarding flow

**Charter id:** C-02 First-time onboarding

**Mission:** Explore sign-up through first successful task with a fresh test account and no help to discover where a new user gets stuck, confused or misled.

**Areas:** Sign-up, email verification (test inbox), profile setup, first task, welcome messages.

**Out of scope:** Account deletion, billing, real email addresses.

**Persona or lens:** First-time user who skips optional steps; second pass keyboard only.

**Environment:** `<target-url>`, build `<build>`, account tag `qa-bash-04`

**Timebox:** 60 minutes

**Prompts, not steps:**
- Skip every optional field. Then fill every field with unusual but valid input (long names, accents, spaces).
- Leave and come back half way through. Use back and refresh.
- Read every message aloud: does it say what the product does and what to do next?
- Compare wording with the help pages (Claims) and with other screens (Product).
- Second pass with the keyboard only: can you finish without a mouse, and can you always see where focus is? (WCAG 2.2 is the Statutes and standards oracle.)

**Oracles to lean on:** Claims, User desires, Purpose, Image (tone and branding), Statutes and standards (accessibility).
