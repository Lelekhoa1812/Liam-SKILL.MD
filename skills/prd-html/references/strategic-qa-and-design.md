# Strategic Q&A coupled with design standards

One coherent interview, not a business questionnaire followed by a technical design form. The respondent sees one flow in their own language; you get both the strategy and the standards.

## Contents

- The evidence chain
- Coupling business and design-standard questions
- Ordering
- Sample section plan for a PRD discovery interview
- Question inventory for design standards
- Package choice and adapting
- Sampling note
- Risk classification

## The evidence chain

Build this table before writing questions. Keep it in the review record.

| Decision | Information needed | Question (id) | Answer form | How we will read it | Owner / action |
|---|---|---|---|---|---|
| Is rebooking in scope for release 1? | How often jobs are rebooked and the effort each takes | `rebook_freq`, `rebook_effort` | Frequency choice; 1 to 5 | If most teams answer weekly or more, include it | PRD author |
| Which roles need access in release 1? | Who touches jobs day to day | `roles_list` | Short text per role (or checklist plus "other") | Count and name distinct roles | Product owner |
| Does the look need to match the client's site? | Existing guidelines and examples | `std_has_guide`, `std_links` | Single choice; text | If a guide exists, follow it; if not, neutral defaults | Designer |

Steps:

1. List the decisions the PRD must make. Typically: problem and scope, users and roles, current workflow, goals and success measures, constraints (budget, time, regulation, systems), risks, priorities, rollout, and look and feel.
2. For each decision, state the information needed. If you cannot, the decision is not ready to ask about.
3. Write the least number of questions that supply that information.
4. Choose the answer form (see `html-patterns.md`).
5. Write how the answer will be read. If the reading is unclear ("we will see"), the question is not ready.
6. Name an owner and a next action. A question with no owner is a candidate to cut.
7. Check for gaps: decisions with no question, questions with no decision, answers that cannot be interpreted.

Add "must not be used to infer": for example, "a 1 to 5 ease rating shows perceived ease, not actual time taken."

## Coupling business and design-standard questions

Reasons to couple:

- The client answers once, in one sitting, in one tone.
- Strategic answers explain design answers (a field team on phones in sunlight needs high contrast and large targets).
- Design answers constrain scope (a mandatory accessibility standard adds work).

How to couple:

- **Place standards questions where the context makes them natural.** After "where do people use this?", ask "Which devices?" and "Does anyone need larger text or a screen reader?"
- **Ask in the client's vocabulary.** Not "supply your design tokens" but "Do you have a style guide or a website we should match? Add a link."
- **Ask what they like and dislike by example.** "Name one website or app your team likes using, and one they dislike. One line on why for each."
- **Ask about constraints, not preferences, first.** Brand rules, legal accessibility duty, devices, languages.
- **Cross-link answers in the handoff.** The device answer in section 2 and the contrast rule in section 5 become one requirement.

Do not ask a non-technical client about colours in hex, font families or breakpoints. Ask for artefacts (guide, link, screenshot) and extract tokens yourself (`learn-client-standards.md`). If the host can supply the artefacts in advance, ask fewer design questions.

## Ordering

1. **Welcome and purpose:** not a question; who, why, how long, what happens next.
2. **Easy context:** role, team, what the organisation does. Low burden, builds momentum.
3. **How it works today:** workflow, tools, volumes.
4. **Pain and goals:** what takes effort, what good looks like.
5. **Constraints and risks:** budget range or limit, dates, regulation, systems that must stay, what must never go wrong.
6. **Users and context of use:** roles, devices, places, accessibility needs.
7. **Look and feel and standards:** guide, examples, tone, language.
8. **Priorities and success:** ranked trade-offs, first-release must-haves, measures.
9. **Sensitive or optional:** anything personal, budget detail, concerns about colleagues. Always optional.
10. **Anything else, and who else to ask.** One optional open question.

Why this order: it moves from easy to demanding, from facts to judgments, and keeps sensitive items after trust has been built and where skipping them costs nothing.

## Sample section plan for a PRD discovery interview

Example: a field-service scheduling tool for a company with 25 technicians. About 24 questions, about 15 minutes.

| # | Section | Questions (answer form) | Decision served |
|---|---|---|---|
| 1 | About you | Role (short text); how long in the role (choice); how involved in scheduling (single choice) | Weights answers; user roles |
| 2 | How work gets scheduled today | Main method (single choice with "Something else"); last job walk-through (long text, optional); tools used weekly (checklist plus "Other") | Current workflow; integrations |
| 3 | What costs you time | Which take most time (choose up to 3); how often a job is rebooked (frequency); ease of finding where a technician is (1 to 5) | Scope and priority |
| 4 | What good looks like | What would be different in 6 months (long text, example given); how you would know it worked (choose up to 2 plus text) | Goals and success measures |
| 5 | Limits and risks | When it needs to be in use (date, optional); budget stance (single choice, optional); what must never go wrong (long text); anything that must stay as is (long text) | Constraints; risks |
| 6 | Who uses it and where | Roles that will use it (checklist plus "Other"); where it is used (checklist); devices (checklist); anyone needing larger text or screen reader (single choice with "Not sure") | Users; accessibility; device scope |
| 7 | Look and feel | Style guide or site to match (single choice then link text); one product the team likes and one disliked (two short texts); tone (single choice: plain and friendly, formal, brief and technical) | Design standards; voice |
| 8 | Priorities | Rank 4 outcomes (rank); first-release must-haves (choose up to 3) | Release scope |
| 9 | Finishing | Who else should we ask (short text, optional); anything we missed (long text, optional) | Next interviews |

## Question inventory for design standards

Pick the ones the host lacks answers to; drop any you already have from artefacts.

- Do you have a style guide, brand guide or design system? (Yes, I can share it; I think so, need to find it; No; Not sure.) If yes: link or "I will email it".
- Is there a website or product we should match in look and feel? (link)
- Name one website or app your team likes using and one they find frustrating. Why? (two short texts)
- How should it sound? (Plain and friendly; Formal and careful; Short and technical.)
- Does anyone who will use this need larger text, high contrast, a screen reader, voice control or captions? (Yes; No; Not sure; I would rather discuss.)
- Are you required to meet an accessibility standard? (Yes, which; No; Not sure.)
- Where will it mostly be used? (Desk; Vehicle; On site; Home. Choose all that apply.) What devices? (Phone, tablet, laptop or desktop, shared computer.)
- What language(s) should it be in? Anyone who reads it in a second language?
- Is there anything we must not use (colours, words, images, a competitor's look)?

## Package choice and adapting

A "package" here means a starting pattern for a type of interview. Pick the nearest and adapt it to the people and the decision; do not reuse wording unchanged.

| Interview purpose | Starting shape |
|---|---|
| New product discovery with a client owner | Sections 1 to 9 above |
| Internal tool for staff (for example approvals) | Emphasise workflow, handoffs, who approves, exceptions, audit needs; add a "what happens when someone is away" question |
| Stakeholder alignment before a PRD | Shorter; priorities, success, concerns; send to several people and compare |
| Redesign of an existing product | Add "what do you do today that the current tool makes hard" and "what must not change" |
| Design-standards intake only | Section 7 plus devices and accessibility; 8 to 10 questions |

If the purpose, audience or risk is unclear, ask the host one consolidated question before choosing.

## Sampling note

Discovery with a handful of stakeholders is qualitative. Do not present counts or percentages from 5 respondents as findings about all users. Record who was asked, how they were chosen, and who was missed (night shift, new starters, customers). Say what the questionnaire cannot tell you.

## Risk classification

The host decides, you flag. Stop and tell the host if the questionnaire would be used to make or materially support decisions about individuals (for example performance ratings, hiring, discipline), to certify compliance, or to report incidents. A discovery questionnaire is not a tool for those, and answers from it should not be used that way.
