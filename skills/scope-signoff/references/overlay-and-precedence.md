# Local overlay and precedence

Read this before step 2 when `local/` exists inside this skill folder, and whenever two sources of rules disagree.

## Contents

1. The overlay
2. Precedence
3. A restyle of a signed pack

## 1. The overlay

Read every file in `local/` before step 2.

- **Existing scope documents.** A file the overlay lists as an existing scope document counts as one: read it in step 1 and treat the job accordingly. If you cannot find it, ask whether it was sent, because the answer sets New pack, Refresh or Returned.
- **Client match.** Each programme section names its client. Use it only when the brief's client matches by name. Ask when the client is not named; a project count alone never matches. Never carry a programme's facts into a different client's pack.
- **House rules** (names, banned words, colours, fonts, reviewers) apply to every pack for that organisation and beat the defaults in this skill and a template's theme, except where the person names a reference file or template for style (section 2).
- **Programme facts** (projects, past decisions, dates, a worked example) are dated context. Use them to propose options and mark them `inferred (source: overlay)` until the person confirms them; the gate will not accept them as known.
- **Where it lives.** `local/` is gitignored, so the overlay is never pushed or published. Installing the plugin from a local marketplace folder copies it into the plugin cache, so it reaches the owner's own setup. A different install has no overlay, which is the "No overlay" case below.
- **No overlay.** The skill's own examples use placeholders such as `<client>`. The brief and the pack always hold real values, found or asked.

## 2. Precedence

From strongest to weakest, everywhere in this skill:

1. A request the person makes in this conversation.
2. House rules.
3. The template or reference file's theme.
4. The defaults in this skill.

Dated overlay programme facts rank below every file the person has approved.

- A named reference file in the request is a request for its style.
- A restyle onto a named template is the person's request, so the template's fonts and colours win; house word and punctuation rules apply to new text only. Status colours stay fixed whatever the order (status-and-symbols.md section 4).
- A house rule that protects the release (reviewer first, never send to the client) is not overridden by a request alone: the person must name the recipient, say to skip the reviewer, and confirm it in the lock call (decision-interview.md section 4).
- A conflict between any two sources is asked in the first grilling round (brief-probe.md section 3), never picked silently.

## 3. A restyle of a signed pack

- Confirm the file is the signed one: its signature table is filled (a blank table means it is not signed). A deck has no signature table, so ask whether the client approved it and record who and when.
- If it is not signed, treat the job as a Refresh with a style change: run steps 1 to 11, ask statuses and dates, and run the house checks on all of it.
- If it is signed, the signed text outranks everything for content. Status colours keep the fixed values in status-and-symbols.md; the template and house rules govern style only.
- A `.dotx` template is saved as `.docx` first. If the named template cannot be found, ask for it before the lock.
