# Review record

Hand the host two things: the HTML file and a short review record. The record says what the file is for, what you checked, what you did not, and what the host must decide. It is not a certificate.

## Contents

- Deliverable
- Record template
- Evidence status words
- Rules for the record
- Example excerpt

## Deliverable

1. The complete HTML file, self-contained, named for its purpose (for example `scheduling-discovery-questions.html`).
2. The review record (Markdown, in chat or beside the file).
3. A one-paragraph cover note the host can send to the client: purpose, time, what to do with the file, how to send it back, who to contact. Draft it, never send it.
4. If the client's standards were studied: the token list and rule list (`learn-client-standards.md`).

## Record template

```markdown
# Review record: <title>, version <n>, <date>

## Purpose and people
- Purpose and decisions this serves:
- Respondents (roles, number, how chosen, who may be missed):
- Accountable owner (host):
- Assumptions made (each marked "confirm"):

## Evidence chain
| Decision | Information needed | Question id | Answer form | Reading | Owner / action |
Gaps: decisions without a question; questions without a decision (should be none).

## Design standards
- Source of standards (guide / site / screenshots / none):
- Tokens used and their source, estimated values marked:
- Deviations for accessibility, with ratios:
- Assets used and permission:

## Flow
- Sections and question count; required count and why each is required:
- Routing: each follow-up, its trigger, and what happens to a saved answer if the trigger changes:
- Ranking or bounded choices used and the reason:
- Stable ids preserved or created:

## Respondent notice and privacy
- Notice text (host approved: yes / no / pending):
- Where answers live and how the file returns:
- Anonymity or confidentiality claims made (should match the notice and be true):
- Sensitive items, why asked, optional:
- Unresolved privacy or retention facts (blocking / not blocking):

## Burden
- Target time; basis (estimate from item mix / measured with n people, range):

## Checks
| Area | Status | Scope, method, limits |
| HTML parses | | |
| Keyboard-only run | | |
| Required errors and recovery | | |
| Bounded multi-select | | |
| Ranking by keyboard | | |
| Conditional follow-up and announcement | | |
| Autosave, restore, clear | | |
| Review and both downloads | | |
| 390px layout, 200 percent zoom | | |
| Contrast of every pair | | |
| Reduced motion | | |
| Screen reader | | |
| Pretest with a real respondent | | |

## Pretest findings (if run)
Participant fit, what they thought each tested question meant, what they changed or skipped, severity, revision made, still open.

## Risks, trade-offs and decisions needed
- Material trade-offs:
- Unresolved risks:
- Decisions the host must make before sending:
```

## Evidence status words

Use exactly one per row:

- **Passed**: you ran it and it behaved as specified. State how.
- **Issues found**: you ran it and found problems; list them and what you did.
- **Not tested**: you did not run it. Say why (no browser, no assistive technology, no respondent).
- **Not applicable**: the feature is not in the file (for example no ranking), with the reason.

## Rules for the record

- Never describe an unrun check as passed. A parse check proves the markup parses, nothing more.
- Keep evidence apart from interpretation. "Participant read 'jobs' as 'tickets'" is evidence; "the term is confusing" is interpretation.
- A comprehension pretest and a usability test answer different questions. Record them separately even if run in one session.
- Do not claim the questionnaire is "accessible", "compliant" or "ready" in general. List what was checked.
- Do not claim the questions are validated, and say answers describe what people report.
- Keep it short. A record is useful if the host reads it in three minutes.
- If there was no real-user pretest, say it in the first lines of the checks section.

## Example excerpt

```markdown
## Checks
| Area | Status | Scope, method, limits |
| HTML parses | Passed | Parsed with a standard HTML parser; no semantic validation |
| Keyboard-only run | Passed | Walked all four steps and both downloads in a desktop browser |
| Ranking by keyboard | Passed | Move up and Move down; reload restored the order |
| 390px layout | Passed | Browser at 390px wide; no horizontal scroll; one device only |
| Screen reader | Not tested | No screen reader available in this environment |
| Pretest with a real respondent | Not tested | No access to a respondent; recommend one dispatcher before sending |
| Contrast | Issues found | Client accent #3a86ff on white is 3.6:1; used for fills only, #1d4ed8 for text |
```
