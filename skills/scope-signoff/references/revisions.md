# Revisions, returns and follow-ups

Read this when the client returned the pack, when a v2 is needed, or for a short change to a built pack.

## Contents

1. The client returned it
2. Building the next version
3. Follow-up changes to a built pack
4. Comments in the doc copy

## 1. The client returned it

Read the returned file or the doc copy, and make one ledger line for each of these. Never fold any of them in silently.

| Returned item | Ledger line | Usual options to offer |
| --- | --- | --- |
| A No with a comment | What the client wants instead | Change the step to match, keep it and explain in the email, discuss at the meeting |
| A No with no comment | What they object to is unknown | Ask the client (question in the email), propose a change, discuss at the meeting |
| A blank row | Not agreed. Blank is never a yes | Ask again in v2, ask in the email |
| An unanswered question | Still open | Keep it in v2 with the same ID, propose an answer for them to confirm |
| A new request inside the agreed projects | Scope change | Add as a new step with the next free ID, or mark it as a later wave |
| A request outside the agreed projects, or a new project (use "Adding a project" below) | Not this scope | Add to "Not included" with "can be scoped separately" in the client's words, offer a separate quote, or propose it as a later phase (see "Later phase" in status-and-symbols.md) |
| A comment on wording only | Edit | Apply; list in "What changed" unless it is a typo fix (section 2) |

Also check: who answered (the signer or someone else), and whether any Yes was conditional ("yes if weekly exports"). A conditional yes is a No with a comment. A date the client gives in their reply (for example "we sign on 15 January") is a fact about the client, not a date you propose: put it in the ledger as `proposed (client's date, source: their email)`, ask the person to confirm it in the lock question, and then state it in the pack as the client's date. The rule against defaulting dates covers dates the supplier would be committing to, not dates the client gives. If a returned row or comment carries no ID (a copy-paste, an email reply), match it to an ID by its text and table position, and confirm the match in the first round.

## 2. Building the next version

- **Version label.** Title line and file name carry the version: "v2", plus the date. A version the client has seen or signed is frozen: keep v1 untouched, and give a copy the client has seen (a shared doc copy, for example) a new copy with its own link for v2. In-place updates in section 4 apply only to drafts the client has not seen.
- **What changed.** Add a short table after "How to read": ID, change, why (the client's comment or a decision). Only changes the client will notice. A typo fix is a spelling, punctuation or capitalisation change that touches no meaning, ID, status, count, date or ask: leave it out of this table and name it in the hand-over. Any other wording edit is listed.
- **IDs.** Keep every ID the client has seen. A dropped step keeps its number in "What changed" as dropped; never reuse it.
- **Status.** Rows the client returned are Changes requested until the new wording is agreed. See status-and-symbols.md.
- **Re-sign.** The sign-off wording names the version and the IDs: "v2 dated <date> replaces v1; signing confirms 1A.1 to 1A.5 and 1B.1 to 1B.6 as the full agreed scope." A fresh empty signature table; any v1 signature is history, not carried over. Until v2 is signed, v1 governs: say so in the wording and confirm it with the person. A typo the person mentions without naming it: show each candidate in one question. A typo-only fix to a signed pack is a follow-up, not Returned: the corrected file is a new file labelled "v1 corrected <date>" (the signed file stays untouched), the hand-over lists it, and no re-sign is needed unless the person says so. A restyle is a new file of the same version, labelled "v1 restyled <date>" (the only added text), with the signed file untouched; ask in the lock call whether a re-sign is needed. If the person asks to edit a signed version in place anyway, ask what the client was told, record the answer and name it in the hand-over; never do it silently.
- **Who sees it first.** The release gate from the brief applies again. A pack that has been to the client once still goes to the reviewer first unless the person says otherwise, which means naming the recipient and saying to skip the reviewer; "send it" alone is asked.

### Adding a project

A project added after sign-off or between versions is one ledger line (a new project the client asked for leaves "Not included" once the person decides to add it; its code is the next free one, never a code used in v1, including a removed one; a step built but not yet seen running has no evidence, so the project is Finishing and the hand-over names the demo that would move it; the call or email that asked for it is recorded with who and when; a request to "send it" does not override the reviewer-first gate: ask the recipient and the gate, decision-interview.md round 3; it reopens `costs`, `dates` and `signers` as questions unless the person already answered them in this round ("keep the dates" is the date answer: record it); costs for the added project are asked, never copied from the other projects; the sign-off wording lists only steps at For sign-off or Works today as agreed and names open steps as not part of this signature; a new step in an agreed project is added the same way), and the person decides its status, IDs (next free number, never reusing a removed one), steps, done-when lines, asks and timeline row. Take the status from evidence (status-and-symbols.md: a partly built project is Finishing and names its open steps). Apply it to every file: summary, its part and confirm table, overview, timeline, its slide, counts, sign-off wording and cover email. If the deck then passes the slide target, ask which to merge.

### Reading tracked suggestions

Read the doc copy with suggestions shown, and diff the baseline against the text with every suggestion rejected (the pre-review text) so each suggestion appears as a difference. Export the doc copy to a file (docx or text) before running pack_check; if no export is possible, say the copy was not checked.

### Removing a project

When the client drops a project, first map their words ("project 2", "the investor one") to a code and name, and confirm the match in a question; then make one ledger line for it and apply it everywhere: the summary table, its part and confirm table, its asks, its rows in the timeline and overview, its slide, the sign-off wording (the IDs signed no longer include it), every count ("two projects"), any cost, credit or usage figure tied to it (ask whether the figure changes; never recalculate it yourself), and the cover email. A project that goes to a later phase is moved, not removed: use "moved" in What changed. A removal, move or addition reopens `costs`, `dates` and `signers` as questions. Keep its IDs in "What changed" as removed; never renumber the rest. Afterwards search every file and the cover email for its name and its code, as for a rename. If the client moves the sign date, re-derive every rule-based or calendar wave from it so none starts before sign-off. A drop by email or call, not in the document, is still a decision: record who said it and when. Ask whether the removed project goes to "Not included, can be scoped separately", is named as a possible later phase, or disappears. Projects the client did not mention keep their status; confirm that in the lock question.

### Carrying the brief forward

A v2 or follow-up starts from the locked brief of the last build, kept in the pack folder as `brief-locked.md` (ask once where the pack folder is if you cannot find it): copy it, set `mode` and `version`, and change only what the new round changes. Fields the round does not touch keep their confirmed values; do not re-ask them. If the last locked brief or the v1 files cannot be found, say so. A v2 is treated as a refresh: rebuild the brief from the files you do have and ask. A follow-up rebuilds only the fields the change touches, keeps the rest at their last locked status from `brief-locked.md` and asks no read-back. With no locked brief but the last-build files, mark the rest `known (source: files of the last build)` and confirm them in one read-back question; with neither, ask for the pack files first and do not lock fields from memory.

## 3. Follow-up changes to a built pack

A short message about a built pack ("make 2C red", "shorter", "move that up") is a change request, not a new pack. A follow-up asks only the questions that change the files it touches: fields it does not touch keep their last locked status and are not re-asked, and the gate runs on the carried brief. A judgement word such as "shorter" is asked for a measure only when the cut would remove a fact the pack states; otherwise propose a size and show the result. An email output counts parts, not paragraphs: name the part by its number in decision-interview.md section 6 and set its length as a word count. Run step 10 in full (it is cheap, and deck comments still need the never-list search); render only the changed pages. A greeting name is the reviewer's name: confirm it against the To address and the directory, never assume a nickname. Map the person's words ("second paragraph", "the greeting") to the greeting line or a numbered email part and show the mapped text for confirmation; the person typing a name is their confirmation of that name, still checked against the To address. A shortening keeps every fact the pack states, including "nothing has gone to <client> yet" and the ask. The lock lists only the lines the change touches; costs, dates and signers keep their locked status unless it touches them. A change to a recipient's name or address is checked against the directory or thread (decision-interview.md round 3) and the To line is kept in step. A cover email is not versioned: it names the version of the pack it carries. A typo in a cover email is fixed in the .txt and resent as a new email. The text of a cover email comes from the .txt saved at the last build, else ask for it. Render only what changed, and say the rest was not re-checked.

1. **Find every place it could apply.** For "make 2C red": the 2C bar on the timeline, the 2C pill on the overview, the 2C project slide's accents, the document's status column. List them.
2. **It is already true** (2C is already red because Gathering context is red): say so, show where, and ask what they see that differs, with a screenshot if they have one. Do not change something else to have done something.
3. **One place fits:** change it, then check the pack stays consistent with status-and-symbols.md (a colour that changes a meaning changes it everywhere, or the person must agree to the exception).
4. **Two or more places fit**, or the colour already carries a status or outcome (red is Gathering context on a pill and First build on a bar, so making a Finishing project red tells the client it has no agreed scope): say what the colour would then claim, and offer the colour that matches the status, a different cue (outline, label, icon), or a change of status (which needs evidence): ask one question naming each place and the meaning it would change, recommended first, or show a before-and-after preview. Do not pick one and hope. A screenshot from the person names the place; read it, and if it still fits two places, ask.
5. **Record it** in the locked brief from the last build: set `mode` to follow-up, add one ledger line for the change, re-run `brief_check.py` (a change that opens a decision blocks until it is locked) and `pack_check.py`, re-render the changed pages, and report exactly which shapes or paragraphs changed and which stayed.

## 4. Comments in the doc copy

Before changing the doc copy, save its current text as a dated file; it is the next diff's baseline.

**A reviewer's edits.** Tracked suggestions and comments left by the reviewer (not the client) are the person's decisions to make, never yours: "accept the sensible ones" means you propose, they decide. List each suggestion as a ledger line with your recommendation (accept, reject, ask), and put in one preview the ones you would accept. Suggestions that contradict each other, rename a project or step, delete a done-when line, or change a status, a date or a client ask each get their own question. Apply only what the person approved; leave the rest as open suggestions and name them in the hand-over. No tool here accepts or rejects a tracked suggestion in an online doc: write each approved change into the document and the deck, then update the doc copy in place by typing the approved text and resolving the matching suggestion yourself if the editor allows it, otherwise listing the ones the person must click through. Never regenerate a file in a way that drops an approved change: build from the approved ledger lines, not from the pre-review text. Put each reviewer item that changes what the client is told in its own question (about ten is normal: more than three go in a second call, and a larger batch takes extra calls; "three rounds" is a guide, not a limit).

**A rename.** A renamed project or step is one ledger line. After applying it, search every file, the file names, document properties, the cover email and the legends for the old name, and run `pack_check.py --never <old name>`.

- Read every open comment before rebuilding the doc copy. Each unresolved comment is a ledger line; quote it.
- Rebuilding must not delete open comments. If a rebuild would remove the text a comment anchors to, keep that block or ask.
- Update the same doc in place while it is a draft the client has not seen. Never replace it with a new doc unless the person asks: the link may already be with a reviewer. A copy the client has seen or signed is frozen (section 2): a v2 is a new copy with its own link.
- Read the doc's current revision just before writing and write with it (if no tool exposes a revision, re-read the doc immediately before writing and compare), so an edit made by someone else in between fails loudly instead of being overwritten. If it fails, re-read, re-diff and ask about the new changes.
- Access for other people (a colleague, the reviewer) is the person's action unless a tool you have can share that doc and they asked in their own words. Work out where the doc lives from its link, find the colleague's address as for the reviewer (decision-interview.md round 3), and confirm who and what access level first. Say plainly when no tool can, and give the steps.
