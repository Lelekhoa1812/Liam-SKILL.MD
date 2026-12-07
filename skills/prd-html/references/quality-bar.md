# Quality bar

Use these checklists before you hand a questionnaire to the host, and when reviewing one written by someone else. A box you cannot tick is a finding. Record findings in the review record (`review-record.md`).

## Contents

- Purpose
- Burden
- Wording
- Flow
- Accessibility
- Honesty about privacy
- Worked example of a failing item

## Purpose

- [ ] Every question maps to a decision the PRD will make (evidence chain row exists).
- [ ] The host can say, for each question, what they will do differently depending on the answer.
- [ ] No question is there "because we always ask it" or "for context" with no use.
- [ ] The page states its purpose in the first two sentences, in the client's words.
- [ ] The questionnaire does not pretend to prove anything. Answers show what people say, not what they do. State that in the review record.
- [ ] Decisions that the questionnaire cannot inform (for example technical architecture) are left for the PRD and not asked.

## Burden

- [ ] Stated time is realistic. Read it aloud at a normal pace: about 5 to 8 seconds for a choice question, 30 to 90 seconds for a short free-text answer, 2 to 4 minutes for a story question.
- [ ] Open-text questions are few (rule of thumb: no more than one in four questions, and at most 3 or 4 that need a paragraph).
- [ ] Required questions are only those the PRD cannot proceed without. Everything else says "optional".
- [ ] Nothing asks the respondent to look something up, count, or recall exact figures without saying approximate is fine.
- [ ] Anything that needs a document or a colleague is flagged as "can come later" so it never blocks submission.
- [ ] Long lists (more than 7 options, more than 5 items to rank) are shortened or split.
- [ ] Return is easy: autosave works, the progress indicator is truthful, and the final step says exactly what to do with the file.

## Wording

- [ ] One thing per question. No "and" joining two ideas or two time frames.
- [ ] Plain words: no product names, acronyms or technical terms the client has not used first.
- [ ] A reference period or unit wherever a number or frequency is asked ("in the last month", "per week", "per technician").
- [ ] Neutral stems: no praise or blame adjectives, no assumed answer ("How much time does the slow booking process waste?").
- [ ] Options are distinct, cover the realistic cases, and include an honest escape ("Something else", "Not sure", "Does not apply") where it fits.
- [ ] Scales have labelled endpoints, one direction, and a stated meaning for the middle if it matters.
- [ ] Hints say what a good answer looks like, with a short neutral example.
- [ ] Error messages tell the person what is missing and how to fix it.

## Flow

- [ ] Starts with an easy, low-risk question about their own work.
- [ ] Sections follow the order in `strategic-qa-and-design.md`: context, current workflow, pain and goals, constraints and risks, look and feel, priorities, success, sensitive or optional last.
- [ ] Related questions sit together; section headings are plain statements ("How you schedule jobs today").
- [ ] Each conditional follow-up has a clear trigger, appears next to its trigger, and tells assistive technology it appeared.
- [ ] Ranking and rating are not both used on the same items (pick one; see `html-patterns.md`).
- [ ] Question ids and option values are stable and meaningful ("sched_method", "spreadsheet"), not wording.
- [ ] The review step shows every active answer with a way to change it, and omits questions that did not apply.

## Accessibility

- [ ] `lang` is set to the respondent's language; passages in another language have their own `lang`.
- [ ] Landmarks: header, main; skip link works and is the first tab stop.
- [ ] Every control has a visible label bound with `for` or by wrapping; groups use fieldset and legend.
- [ ] Required state is written in words ("required"), not only an asterisk or colour.
- [ ] Focus ring is always visible (at least 2px) and not hidden by overflow.
- [ ] Text contrast at least 4.5:1, large text and control borders at least 3:1. Test the client's colours, not the starter's.
- [ ] Nothing depends on colour alone (errors have text, selection has a tick or border change).
- [ ] Targets are at least 44px tall on touch; spacing prevents mis-taps.
- [ ] 390px wide: single column, no horizontal scroll, buttons reachable without zooming.
- [ ] 200 percent zoom and text-only enlargement do not clip content.
- [ ] Reduced motion is respected; there is no auto-advance, carousel or timed step.
- [ ] Dynamic changes (a follow-up appearing, a count reaching its limit, a rank change) are announced through a polite status region without moving focus unexpectedly.
- [ ] After moving to a new step, focus lands on that step's heading.
- [ ] Ranking works with buttons alone; no drag-only interaction.
- [ ] The whole flow can be completed with the keyboard alone, including download.

## Honesty about privacy

- [ ] The page says who is asking, why, how the answers are used, and how to withdraw or ask a question.
- [ ] It says truthfully where answers live: "on this device until you download and send them".
- [ ] No claim of anonymity, confidentiality, encryption or compliance that you cannot demonstrate (see `ethics-privacy-trust.md`).
- [ ] Sensitive or personal questions are optional and last, or removed.
- [ ] Names, emails and phone numbers are asked only if the host needs to follow up, and the reason is stated.
- [ ] Free-text hints warn against including customer personal data or passwords.

## Worked example of a failing item

Draft: "Do you agree the current scheduling process is inefficient, and which integrations would you require?" (required, free text).

Findings:

- Two questions in one (opinion and integrations); the second asks for solution detail the respondent cannot judge.
- Leading ("inefficient"), agree-only framing.
- Required free text with no example.
- No decision named.

Rewrite as two separate items. First: "In a normal week, how often does a job get rebooked because the first booking did not work out?" with frequency choices and a reference period. Second: "Which other tools does your team use every week to do its job?" with a checklist, "Something else" and "None", optional. Decision served: whether integrations enter the first release.
