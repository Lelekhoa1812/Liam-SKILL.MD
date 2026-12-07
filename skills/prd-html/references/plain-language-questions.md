# Plain-language questions

The respondent is an expert in their own work and probably not in software. Ask about what they do, see and want. Keep technical decisions for the PRD.

## Contents

- Principles
- One thing per question
- Reference periods and units
- Neutral wording
- Choices and scales
- Hints and examples
- Jargon to plain table
- Before and after
- Anti-patterns

## Principles

1. **Ask about their world, not your solution.** They can tell you what happens when a job is rebooked. They cannot tell you whether you need an event queue.
2. **Use their words.** If they say "jobs", do not write "work orders" or "tickets".
3. **High level first, detail only where it changes a decision.** Start with "how does it work today", not "list every field".
4. **Short.** A question stem is one sentence, ideally under 20 words. Put extra context in a hint under it.
5. **Make answering easy.** Choices when you can predict the answers, text when you cannot.
6. **Never test them.** Wording should never make a person feel they should know a term.

## One thing per question

Split any question that contains "and", "or", two time frames, or two subjects.

- Bad: "How often and how well does the booking system work for your team and customers?"
- Good, as three questions:
  - "In a normal week, how often does a booking need to be changed after it is made?" (frequency choices)
  - "How easy is it for your team to change a booking?" (1 to 5, endpoints labelled)
  - "How easy do customers find it to change a booking?" (1 to 5, endpoints labelled, with "Not sure")

Test: can you answer the question with a single word or a single choice? If the honest answer would be "yes to the first part, no to the second", it is two questions.

## Reference periods and units

State when and about what.

- Bad: "How many jobs do you do?"
- Good: "In a typical week, about how many jobs does your whole team complete?" with hint "A rough number is fine."
- Bad: "Is it slow?"
- Good: "From a customer calling to a technician being booked, how long does it usually take?" with choices (under 5 minutes, 5 to 30 minutes, 30 minutes to 2 hours, longer, it varies a lot).

Rules:

- Use the shortest period the person can recall reliably: last week for routine events, last month for occasional, last year only for rare big events.
- Say the unit: per technician, per customer, per site.
- Say who "you" means: "you personally" or "your team".
- Use ranges that do not overlap and cover everything (0 to 4, 5 to 9, 10 or more).

## Neutral wording

- Remove praise and blame words: slow, painful, outdated, modern, efficient, easy-to-use.
- Do not hint at the answer you hope for. "How much would a mobile app help?" assumes a benefit.
- Avoid yes/no where degree matters. "Do you have problems with scheduling?" gets yes from everyone. Ask how often a specific thing happens.
- Avoid double negatives ("Would you not prefer not to...").
- Avoid absolute words (always, never, all) in the question unless they are the point.
- Use matched positive and negative ends on scales, in one direction.
- Ask "what happens when..." rather than "why don't you...", which sounds like blame.

## Choices and scales

- Options are distinct, cover the realistic cases, and are about the same length.
- Always offer an honest way out when it fits: "Something else", "Not sure", "Does not apply to us". Keep "None of these" for lists where choosing nothing is a real answer; do not combine it with other selections.
- Order options logically (time order, size order), not by what you hope they choose. If order does not matter, it can be varied (see `html-patterns.md`).
- For scales, use 5 points, label both ends in words ("Very hard" and "Very easy"), and number the points. Do not mix scale directions in one page.
- Limit choose-many to a bounded number ("Choose up to 3") when you need priorities; otherwise people tick everything.

## Hints and examples

A hint sits under the question in muted text.

- Say what the question is for if it is not obvious: "We ask because it affects how many people need training."
- Say what level of detail is expected: "One or two sentences is plenty."
- Give a short neutral example for open text, not a model answer to copy: "For example: a job booked for the wrong day, a part that was not in the van."
- Say if approximate is fine, and if they can skip it.

## Jargon to plain table

| Avoid | Ask instead |
|---|---|
| "What are your integration requirements?" | "Which other tools does your team use every week to do its job?" |
| "Describe your user personas." | "Who uses this day to day? List the roles, for example dispatcher, technician, office manager." |
| "What is your SLA for response time?" | "How quickly do you promise to get back to a customer, and is that written down anywhere?" |
| "What are your non-functional requirements?" | "What must never go wrong? For example the system being down at 8am, or a customer's address being seen by the wrong person." |
| "What is your MVP scope?" | "If we could only fix three things in the first version, which would they be?" |
| "Do you need SSO?" | "Do your staff already sign in to other work tools with one company login? Which?" |
| "What is your data retention policy?" | "How long do you need to keep job records, and does anyone tell you how long that must be?" |
| "What are the KPIs?" | "How will you know in six months that this has worked? What would you look at?" |
| "Which roles need RBAC?" | "Are there things some people should be able to see or change and others not? Give an example." |
| "Is the system mobile responsive?" | "Where do people use this: at a desk, in the van, on site, at home? On which devices?" |
| "Provide your brand guidelines and design tokens." | "Do you have a style guide or a website we should match? Send a link or a few screenshots." |
| "What is your accessibility conformance level?" | "Does anyone who will use this need larger text, a screen reader, or other support? Are you required to meet a standard?" |
| "Describe the stakeholders." | "Who else needs to agree before this goes ahead?" |
| "What are the pain points in the current workflow?" | "What part of getting a job done takes more effort than it should?" |

## Before and after

| Before | Problem | After |
|---|---|---|
| "Do you want real-time notifications?" | Jargon, leading, yes/no | "When a job changes, who needs to know, and how quickly? Choose the closest." (choices from "straight away" to "next morning") |
| "How satisfied are you with the current system and support?" | Two subjects | Two separate 1 to 5 questions |
| "What features do you want?" | Invites a wish list, asks them to design | "Think of the last time something went wrong. What would have made it easier?" |
| "Rate the importance of reporting, scheduling, invoicing, and inventory." | Four items, no trade-off, everything is important | Rank four items, or "Choose up to 2 that matter most" |
| "Is data security important to you?" | Everyone says yes | "What information in this system would cause real problems if the wrong person saw it?" |
| "Will you have budget approval?" | Sensitive, vague | "Who decides whether this goes ahead, and what do they need to see?" |
| "How is the process currently?" | Vague | "Walk us through the last job from the first phone call to the invoice. Roughly what happened at each step?" |

## Anti-patterns

- **Solution in the stem:** "Would you like a dashboard with drill-down?"
- **Wish-list question:** "What features do you want?" Answers are unranked and unreasoned.
- **Hypothetical future behaviour:** "Would you use this?" People say yes. Ask about the last time they had the problem.
- **Assumed knowledge:** "Which API..." "Your CRM..." when you do not know they have one.
- **Required free text** with no hint.
- **Mandatory demographic or personal data** with no use.
- **A rating grid** of many items. It is slow and invites straight-lining.
- **Mixed instructions:** "Select all that apply, but rank them" in one control.
- **Pretending closed choices are complete** with no "Something else".
- **Jokes or slang** that do not travel across cultures or to second-language readers.
