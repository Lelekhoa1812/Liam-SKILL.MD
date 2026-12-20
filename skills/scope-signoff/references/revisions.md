# Revisions, returns and follow-ups

Read this when the client returned the pack, when a v2 is needed, or for a short change to a built pack.

## Contents

1. File states: draft, seen, signed
2. The client returned it
3. Building the next version
4. Adding, removing and moving projects
5. Follow-up changes to a built pack
6. Comments in the doc copy

## 1. File states: draft, seen, signed

This section is the one definition of when a file may be edited. Every other file in this skill points here.

**How to tell.**
- **Seen:** the client has seen it (sent, or shown in a meeting). Ask in step 1: "Has the client seen this file?" A status deck marked "sent 24 Nov" means yes.
- **Signed:** the file's signature table holds the named signer's name and a date. A blank table is a draft. A deck has no table, so ask whether the client approved it and record who and when.
- **Draft:** neither.
- A file is in the strongest state that applies (signed beats seen beats draft), whatever the mode.

**What may change, by state.**

| Change | Draft | Seen | Signed |
| --- | --- | --- | --- |
| Typo only (spelling, punctuation, capitalisation, touching no meaning, ID, status, count, date or ask; the "v1 corrected" label applies to pack files, not to an email) | Edit in place | Corrected copy labelled "v1 corrected <date>" (Recommended), or leave it | Same; the signature table stays as signed, the signed file stays untouched, no re-sign unless the person says so |
| Wording or scope change | Edit in place | v2 as a new file with its own link | v2 as a new file with its own link, and the re-sign question (section 3) |
| Restyle | Rebuild onto the template, replacing the draft after saving a dated copy | New file "v1 restyled <date>" | New file "v1 restyled <date>"; ask in the lock call whether a re-sign is needed |
| Doc copy (online) | Update in place, keeping comments and its link | New copy with its own link | New copy with its own link |
| Cover email | Edit the .txt in place if unsent | A sent email gets a new email, also for a wording change | Same as seen |

- **Editing a seen or signed file in place** happens only when the person asks in their own words, after you say what the client saw or signed and ask what the client was told. Record the answer and name it in the hand-over. If a requested change would edit such a file and nobody mentioned it, raise that question first. Editing it is never offered as an option; the question is asked, and a new copy is the default (section 1).
- **Carrying comments.** Carry each open client comment on v1 into the new copy as a ledger line and a pasted comment, or resolve it with the person.
- **Superseded note.** Ask the person whether the old online doc copy gets a "superseded by v2" note. Never add it to a signed file itself; the signed file stays untouched. Put the v2 link in the cover email.
- A typo found in a round that also changes scope is fixed in v2 and listed in the hand-over. A typo the person mentions without naming: show each candidate in one question.

## 2. The client returned it

Read the returned file or the doc copy, and make one ledger line for each of these. Never fold any of them in silently.

| Returned item | Ledger line | Usual options to offer |
| --- | --- | --- |
| A No that says the client will do it themselves (a No with any other reason is the "No with a comment" row; if the reply could also mean "change it", ask) | A removal (section 4) | Not included, can be scoped separately; a possible later phase; disappears |
| A conditional yes ("yes if weekly exports") | Changes requested on its row; its steps are "not part of this signature" until the condition is agreed (never "Not included" unless the client says No) | Add the step (an addition, with its own cost and dates), keep the original, discuss at the meeting |
| A reply or signature from someone other than the named signer | Not a signature | Ask the named signer, or someone they confirm in writing |
| A plain yes from the named signer | Recorded as agreed by the client; the status pill still follows the evidence, never the yes, and a Finishing step is not agreed by it | |
| A No with a comment | What the client wants instead | Change the step to match, keep it and explain in the email, discuss at the meeting |
| A No with no comment | What they object to is unknown | Ask the client (question in the email), propose a change, discuss at the meeting |
| A blank row | Not agreed. Blank is never a yes | Ask again in v2, ask in the email |
| An unanswered question | Still open | Keep it in v2 with the same ID, propose an answer for them to confirm (a cost or other commercial item is asked, never proposed) |
| A new request inside the agreed projects | Scope change | Add as a new step with the next free ID, or mark it as a later wave |
| A request outside the agreed projects, or a new project (section 4) | Not this scope | Until the person decides to add a new project (section 4): add to "Not included" with "can be scoped separately" in the client's words, offer a separate quote, or propose it as a later phase (status-and-symbols.md, "Later phase") |
| A comment on wording only | Edit | Apply; list in "What changed" unless it is a typo fix |

Also check:
- **Who answered.** The named signer is the person the brief's `signers` field names for the client. When the field says "client to name at signing", the name the client gives in writing before signing is the named signer. A signature by anyone else is not a signature: record who signed, ask the person, and keep the pack unsigned until the named signer, or someone the named signer confirms in writing, signs. If a named signer says someone else will sign, ask them to confirm that person in writing.
- **One reply with a yes and a signer change.** The yes counts as the client's agreement; the pack stays unsigned until the named signer, or the person they confirm in writing, signs.
- **A conditional yes on a whole project** takes it out of the signature wording until the condition is agreed (list it as not part of this signature).
- **A date the client gives** (for example "we sign on 15 January") is a fact about the client, not a date you propose. Put it in the ledger as `proposed (client's date, source: their email)`, ask the person to confirm it in the lock question, then state it in the pack as the client's date (this is the client's fact, not a date the supplier proposes, so the commercial rule in SKILL.md does not apply). The rule against defaulting dates covers dates the supplier would be committing to, not dates the client gives.
- **No ID on a returned row or comment** (a copy-paste, an email reply): match it to an ID by its text and table position, and confirm the match in the first round.

## 3. Building the next version

- **Version label.** The title line and file name carry the version ("v2") and the date of the lock call.
- **What changed.** Add a short table after "How to read": ID, change, why (the client's comment or a decision). List only changes the client will notice. Typo fixes are left out and named in the hand-over; any other wording edit is listed.
- **IDs.** Keep every ID the client has seen in the pack (a deck may still omit one, deck-pattern.md section 1) (a deck that never showed an ID need not add it). A dropped step keeps its number in "What changed" as dropped; never reuse it.
- **Status.** Rows the client returned are Changes requested until the new wording is agreed. See status-and-symbols.md.
- **Re-sign.** A scope change always asks the re-sign question in the lock call, with these options: re-sign the full v2 (Recommended), re-sign only the changed IDs, or no re-sign (the person's decision, recorded with who agreed).
  - The sign-off wording names the version and the IDs: "v2 dated <date> replaces v1; signing confirms 1A.1 to 1A.5 and 1B.1 to 1B.6 as the full agreed scope."
  - The signature table is fresh and empty. For a full re-sign it covers every agreed ID, not only what changed. For "only the changed IDs" it lists the changed IDs and the wording says v1's signature stands for the rest.
  - Steps still open belong to no agreed ID: list them as "not part of this signature".
  - Dates the client signed stay as `known (source: signed v1)` (the gate needs the word "signed" in the source) unless the person changes them or a milestone date has passed (then ask; a version or signature date is not a milestone and stays).
  - A v1 signature is history, not carried over (an "only the changed IDs" re-sign says in its wording that v1's signature stands for the rest, and the person confirms that). If v1 was signed it governs until v2 is signed (say so in the wording and confirm it with the person). If v1 was returned unsigned, nothing governs yet.
- **Who signs.** "The same signers" carry over unless the client changed them: confirm that per party (client and supplier) in the signers question of the lock call.
- **Who sees it first.** The release gate from the brief applies again. A pack that has been to the client once still goes to the reviewer first unless the person names the recipient and says to skip the reviewer; "send it" alone is asked.

### Carrying the brief forward

A v2 or follow-up starts from the locked brief of the last build, kept in the pack folder as `brief-locked.md` (ask once where the pack folder is if you cannot find it). Copy it, set `mode` and `version`, and change only what the round changes. Fields the round does not touch keep the status they had when locked (`confirmed`, `known` or `na`: the field statuses, not the decision status) and are not re-asked.

With no locked brief:
- A v2 uses the refresh method: rebuild the brief from the files you have and ask. The `mode` field stays Returned if the client returned the pack.
- A follow-up rebuilds only the fields the change touches and marks the rest `known (source: files of the last build)`, except costs, signers, dates and other blocked fields, which stay `unknown` until the next sentence. Confirm costs, signers, dates and any other blocked field in one question whose preview lists them (the person's yes marks those fields `confirmed`), never one by one.
- In a follow-up, dates carried from the last build stay as the pack states them, and a past date in an untouched part is marked "(history)" without asking. In every other mode an added item's dates, and any past milestone date, are asked.
- An untouched file that uses words outside the status table is named in the hand-over and fixed only if asked.
- With no last-build files either, ask for the pack files first and lock nothing from memory.

## 4. Adding, removing and moving projects

### Adding a project or a step

One ledger line; the person decides status, IDs, steps, done-when lines, asks and the timeline row.

- **Origin.** A new project the client asked for leaves "Not included" once the person decides to add it. Record who asked and when.
- **Code.** The next code in the pack's scheme (1A, 1B, then 1C), never one used in v1 (a removed one included); ask if no scheme is visible. A new step takes the next free step ID of its project.
- **Status.** From evidence (status-and-symbols.md): a partly built project is Finishing and names its open steps. A step built but not yet seen running is Finishing too (never Works today or For sign-off), and the hand-over names the demo that would move it.
- **Reopened.** The added item's costs (asked, never copied from other projects: set `costs` back to `unknown` for the item until the person answers) and dates (written as their own clause; "keep the dates" alone does not cover them, and a past date is still asked). Signers carry over unless the client changed them (the lock call still confirms them per party, as under Who signs).
- **Sign-off.** Only steps at For sign-off or Works today are agreed. A project with no built step, or whose built steps are all Finishing, is not signed: list it as not part of this signature.
- Apply it to every file: summary, its part and confirm table, overview, timeline, its slide, counts, sign-off wording and cover email. Check Part 1 and the document structure again. If the deck then passes the slide count in the brief's length field, ask which to merge.

### Removing or moving a project

1. Map the client's words ("project 2", "the investor one") to a code and name, and confirm the match in a question.
2. Make one ledger line and apply it everywhere: the summary table, its part and confirm table, its asks, its rows in the timeline and overview, its slide, the sign-off wording (the IDs signed no longer include it), every count ("two projects"), any cost, credit or usage figure tied to it (ask whether the figure changes; never recalculate it yourself), and the cover email.
3. A project that goes to a later phase is moved: shown with the Later phase label on v2's overview and left out of v2's sign-off wording, while v1 still governs it until v2 is signed. One that goes away is removed. What changed says which and keeps its IDs. Never renumber the rest.
4. A removal or move asks whether `costs` and `dates` change for what is left (signed values stay `known (source: signed v1)` unless the person says they change); `signers` only if the client changed them.
5. Afterwards search every file and the cover email for its name and its code, as for a rename.
6. If the client moves the sign date, re-derive every rule-based or calendar wave from it so none starts before sign-off.
7. A drop by email or call, not in the document, is still a decision: record who said it and when. Ask whether it goes to "Not included, can be scoped separately", is named as a possible later phase, or disappears. Projects the client did not mention keep their status; confirm that in the lock question.

### Reading tracked suggestions

Read the doc copy with suggestions shown, and diff the baseline against the text with every suggestion rejected (the pre-review text) so each suggestion appears as a difference. Export the doc copy to a file (docx or text) before running pack_check; if no export is possible, say the copy was left unreviewed (the gate reads "not checked" as a pending word).

## 5. Follow-up changes to a built pack

A short message about a built pack ("make 2C red", "shorter", "move that up") is a change request, not a new pack. A typo-only fix to a signed pack is a follow-up; a scope change after signature is Returned.

- **Questions.** Ask only what changes the files it touches. With the locked brief there is no read-back; the lock lists only the touched lines, and costs, dates and signers keep their locked status (carried forward unchanged, so the `na` rule in brief-probe.md section 2 is met). With no locked brief the brief is rebuilt for the touched fields and the blocked fields are confirmed in one question.
- **Judgement words.** "Shorter" is asked for a measure only when the cut would remove a fact the pack states. Otherwise propose a size (about a third shorter, or the next smaller whole page or slide count) and show the result.
- **Checks.** Run step 10 in full (deck comments still need the never-list search); render only the changed pages and say the rest was not re-checked.

**Cover email in a follow-up.**
- Count parts, not paragraphs. Map the person's words ("second paragraph", "the greeting", "the subject") to the subject line, the greeting line or a numbered part in decision-interview.md section 6 and show the mapped text for confirmation. The subject line and the greeting are not numbered parts.
- The person typing a name confirms the name; check it against the To address and the directory, do not shorten or lengthen a name yourself. A typed name that differs from the directory or the To address (a nickname, for example) is shown beside it in one question.
- A shortening keeps every fact the pack states, including "nothing has gone to <client> yet" and the ask.
- The email is not versioned: it names the version it carries. Take its text from the .txt saved at the last build (else ask the person to paste it, and ask whether it was already sent) and diff against it.
- An unsent email is edited in place in the .txt (written only after the gate prints READY). A sent email gets a new one for the person to send once the release gate allows it; a typo or wording change after sending is a new email too. In a round that also changes scope, the v2 email carries the fix.

**"Make 2C red" style requests.**
1. **Find every place it could apply.** For "make 2C red": the 2C bar on the timeline, the 2C pill on the overview, the 2C project slide's accents, the document's status column. List them.
2. **It is already true** (2C is already red because Gathering context is red): say so, show where, and ask what they see that differs, with a screenshot if they have one. Do not change something else to have done something.
3. **One place fits:** change it, then check the pack stays consistent with status-and-symbols.md (a colour that changes a meaning changes it everywhere, or the person must agree to the exception).
4. **Two or more places fit**, or the colour already carries a status or outcome (red is Gathering context on a pill and First build on a bar, so making a Finishing project red tells the client it has no agreed scope): say what the colour would then claim, and offer the colour that matches the status, a different cue (outline, label, icon), or a change of status (which needs evidence). Ask one question naming each place and the meaning it would change, recommended first, or show a before-and-after preview. Do not pick one and hope. A screenshot from the person names the place; if it still fits two places, ask.
5. **Record it** in the locked brief from the last build: set `mode` to follow-up, add one ledger line for the change, re-run `brief_check.py` (a change that opens a decision blocks until it is locked) and `pack_check.py`, re-render the changed pages, and report exactly which shapes or paragraphs changed and which stayed.

## 6. Comments in the doc copy

Before changing the doc copy, save its current text as a dated file; it is the next diff's baseline.

- Read every open comment before rebuilding the doc copy. Each unresolved comment is a ledger line; quote it.
- Rebuilding must not delete open comments. If a rebuild would remove the text a comment anchors to, keep that block or ask.
- Update the same doc in place only while it is a draft (section 1). A draft copy is never replaced with a new doc unless the person asks: the link may already be with a reviewer. A copy the client has seen or signed gets a new copy with its own link (section 1).
- Read the doc's current revision just before writing and write with it (if no tool exposes a revision, re-read the doc immediately before writing and compare), so an edit made by someone else in between fails loudly instead of being overwritten. If it fails, re-read, re-diff and ask about the new changes.
- Access for other people (a colleague, the reviewer) is the person's action unless a tool you have can share that doc and they asked in their own words. Work out where the doc lives from its link, find the colleague's address as for the reviewer (decision-interview.md round 3), and confirm who and what access level first. Say plainly when no tool can, and give the steps.

**A reviewer's edits.** Tracked suggestions and comments left by the reviewer (not the client) are the person's decisions to make, never yours: "accept the sensible ones" means you propose, they decide.
- List each suggestion as a ledger line with your recommendation (accept, reject, ask), and put in one preview the ones you would accept.
- Suggestions that contradict each other, rename a project or step, delete a done-when line, or change a status, a date or a client ask each get their own question. Put each reviewer item that changes what the client is told in its own question (about ten is normal: more than three go in a second call, and a larger batch takes extra calls).
- Apply only what the person approved; leave the rest as open suggestions and name them in the hand-over.
- No tool here accepts or rejects a tracked suggestion in an online doc: write each approved change into the document and the deck, then update the doc copy in place by typing the approved text and resolving the matching suggestion if the editor allows it, otherwise list the ones the person must click through.
- Never regenerate a file in a way that drops an approved change: build from the approved ledger lines, not from the pre-review text.

**A rename.** A renamed project or step is one ledger line. After applying it, search every file, the file names, document properties, the cover email and the legends for the old name, and run `pack_check.py --never <old name>`.
