# Decision interview

Read this before asking the person anything after the brief, and when a round needs question templates.

## Contents

0. Before the rounds
1. Rules for asking
2. Round 1: reconcile
3. Round 2: executive trim
4. Round 3: delivery
5. The lock question
6. Cover email
7. Recording decisions

## 0. Before the rounds

The brief probe in `brief-probe.md` runs first and settles the reader, decision, signers, length, style, exclusions, dependencies and release gate. The rounds below handle what the diff and the draft turn up, and must not re-ask a field the brief has confirmed. In a new pack there is no diff: round 1 asks only the questions that need none (past dates, style precedence when a reference file is used, client requests that break a house rule, signers who want different things), and you ask them in the first grilling round. If the person already named the cuts ("too technical, keep it modest"), round 2 proposes their cuts as the recommended option rather than starting fresh.

## 1. Rules for asking

Use the structured question tool (for example `AskUserQuestion` in Claude Code or `AskQuestion` in Cursor; without one, ask in one numbered chat message and wait), at most four questions a call, recommended option first with "(Recommended)". Each question names the items in it, because the person may see only the dialog. Describe the consequence of each option in one line. Stop after the call and wait. Handle skips, free text and refusals as in `brief-probe.md` section 5.

## 2. Reconcile (interview round 1; in a refresh or a returned pack, ask these in the first grilling call, after only the brief blockers that do not depend on the diff)

One question per difference that changes meaning. Group pure typo fixes into one question. Typical ones:

- **Past dates.** Any milestone before today: extend the axis with dates the person gives or a source holds (never invented), label it as history, or switch to rule-based waves. In a restyle of a signed file the signed dates stay: the only permitted changes are the ones listed in consistency-pass.md section 5 (a "(history)" label in the same clause as the date, the "v1 restyled <date>" line, an approved front summary, moved footer text, cleared internal properties), each listed as a difference.

- **Which file wins?** When two decks, or a deck and the document, disagree: a file the person edited by hand, the document, or decide per difference. Name both wordings. A reviewer's edit is never the default winner: it is a proposal the person decides (revisions.md).
- **Which steps are still open?** Options by count, each naming the step IDs and what it changes in every file.
- **What does the open step still need?** For example connect, recheck, or both. Name the old and new wording.
- **Which questions to the client survive?** Match the deck, keep all, or drop named ones. Dropped IDs are not reused.
- **Fix house-word and punctuation slips in the person's edits?** Fix all, fix only house-word and punctuation slips, or leave their file alone. Quote each slip.
- **Client asks for something a house rule hides.** For example the CFO asks "what will this cost per month?" while hours and rates never reach the client: first ask whether any figure may be shared at all (also when `costs` is excluded); if so, give a total or monthly usage estimate without rates (a figure the person has confirmed, never one you calculated, and never a total worked out from hours times rates), answer in the cover email or meeting instead, or share a figure the person has confirmed in the pack (the person who owns the pack approves it; record who). Hours and rates are never an option: `--no-rates` always applies.
- **Signers want different things.** For example one wants it short, the other wants every cost line: say which signer each part serves (short main document, costs appendix for the second signer), or ask which signer governs.
- **Style precedence** (whenever a reference file is used, in any mode). When the reference file's font or colours conflict with the house rules: follow the named reference or template for this file (Recommended when the person named it: a named reference is a request for its style), follow the house rules (Recommended when the person named none), or mix (name what comes from each).
- **House word list and required words.** Ask both: words that must not appear in client-facing files (for `--banned`, or none) and words the house never drops (for `--required`, or none). Skip when the overlay or the person already gave them.
- **Slides to keep** (restyle or refresh of a deck). Merged set, all slides restyled, or a named shorter set; with or without a title slide; speaker notes kept, dropped or rewritten.

## 3. Round 2: executive trim (not in a restyle)

A restyle of an unsigned file runs as a Refresh (SKILL.md) but its content is unchanged, so this round is skipped unless the person asks to trim.

- How lean: about five pages, summary plus appendix, or about three pages.
- What to cut, multi-select, built from what is actually in the draft: numeric thresholds and caps, field or column lists, vendor or lookup mechanics, template or option inventories, repeated per-step checklists and comment lines.
- Component tables (modules, nodes, stages): short list, two columns (component and done when), or keep.
- Repeated done-when lists: merge into the confirm tables.
- Asks: full checklist now, or one line plus "we will send your admin a setup checklist".

## 4. Round 3: delivery

- **Reviewer.** When the person gives only a role ("our reviewer") and no name, offer the names found in the last build's brief, the email thread or the doc copy's share list as options, then search as below. Search the person's directory or contacts (if no tool can, say so and ask for the address) for the typed name and organisation, then for the name alone, the organisation alone, and close spellings of both. One match: confirm it with the address shown. Several people, or one person with several addresses: list them as options, the one matching the typed organisation first. None, or the organisation differs from what was typed: say so and ask for the address. Never guess an address and never pick silently. An address from the overlay, memory or an old thread is a proposal: show it with the directory result and confirm it. A recipient is locked only with an address the person saw.
- **Purpose.** Review before the client, for information, or hand over to forward.
- **Attachments and links.** Which files, and whether the reviewer can open the doc link (if not, sharing is the person's step).
- **Copy.** Who, with addresses found the same way as the reviewer.
- **Release gate.** The brief's `release-gate` field holds `reviewer first` (name the reviewer), `nobody reviews first` (the person decided, with the date), or `waits on <person or meeting>`, or a combination such as `reviewer first, then waits on <person>`. A request in the conversation to skip the reviewer is a ledger line that changes the field once the person names the recipient; the lock call confirms it. Ask also whether the email should ask the reviewer to check the pack.
- **Wording.** Show the email in an option preview and ask for edits; offer a shorter version as the second option.
- **Form.** Copyable text block (default), a draft in their mail client, or sent. Create a draft or send only if the person chose it in their own words, and confirm the recipient as above first.
- **Sending for the person** (they asked, in their own words, and a tool can send): only after the gate prints READY, the recipient's address was confirmed from the directory, and the final subject, body and attachments were shown in a preview and approved in one last question. A send to the client also needs the release gate to say `nobody reviews first`; an email to the reviewer under `reviewer first` needs only the steps above. "Just send it" at the lock question names no recipient and no final text, so it is not an instruction to send: ask the recipient, confirm the address from the directory, show the final text once and wait for the approval. Then report what was sent, to whom, and when.

## 5. The lock question

One question call, after the rounds and before any file is written:

1. The first question's text reads the brief back in two sentences (who reads it, what they decide), then lists every brief field still `inferred` (overlay facts included) with its value, then the ledger, one line each: ID, decision, files it changes. Options: "Build with these (Recommended)" (locks every proposed wording and layout line as shown, and confirms the inferred fields listed above it (set each to `confirmed` with the date), except the reader, the release gate, the client's name, any recipient, costs, dates, signers, statuses and anything commercial (any line that promises cost, credits, hours, or a date or length the supplier has not agreed), which always get their own question (the one exception is a follow-up with no locked brief, which confirms the blocked fields in one preview question: revisions.md section 5); say so in the option text). The one exception is a field the round does not touch and carries unchanged from the last build (revisions.md section 3, Carrying the brief forward) or "Change something" (they type the IDs and the change).
2. Every `open` or `skipped` line, and every `proposed` line that changes what the client is told (a status, an ask, a cap or a number in a done-when, a step in or out of scope, a date, a recipient, a rename, a deleted or reworded done-when line), gets its own question in the same call (at most three such questions beside the lock question, since a call holds four), your proposed default first. One click on "Build with these" locks only proposed wording and layout choices; it never settles an item the person was not shown, either as its own question or as a listed item in a preview they approved (the batched content preview in brief-probe.md counts).
3. Call order: when more than three such items need their own question, send them in a call first; the lock question is always the last call.

A front summary is shown in full, in the first question's option preview or printed in chat above the call, and is never locked by "Build with these": it gets its own question. If the ledger is longer than about twelve lines, print it in the chat just above the call, and keep the question text to the read-back and "the list above"; a dialog the person cannot read is not a confirmation.

Mark a line `locked` with the date only when its answer is the exact label of an option the person clicked in this lock call, or their own words; a line you wrote yourself stays `proposed`. Then run `brief_check.py` again, and write nothing until it prints READY.

**What a skip does at the lock, by kind of item.** A skipped item is asked once more; skipped twice, it gets its own question in the lock call with your proposed default first. If the person skips it there too:

| Item | Result |
| --- | --- |
| Ordinary wording, layout or content | `dropped` with the reason "(skipped at lock)"; it stays out of the pack and is named in the hand-over |
| A reconcile item (which file wins) | Never dropped. The pack holds the conflicting wording as an open question to the client, or the person names the winning file |
| A client's written or spoken request or No (record who and when; for example "we also need weekly exports") | Not dropped unless the person decides (revisions.md section 4); by default it goes to "Not included, can be scoped separately" in the client's words, the row it concerns shows what stays open before re-sign, and the hand-over names it |
| The person's own hand edits to a file | They stand as made; a skip never reverts or removes them |
| A question the client still has to answer (for example their unanswered question from v1) | Never dropped. It stays in the pack under its ID as a question to the client |
| Costs, credits and prices the supplier has not agreed | Never defaulted. At the lock it is asked as its own question with "Leave costs out of the pack" as an option; only the person's decline sets `costs` to `excluded`. A skip leaves `costs` open, the gate blocks, and the hand-over names it |
| Dates | Asked again in the next call; skipped twice, asked in the lock call as its own question with "no calendar dates" (sequence axis, rule-based waves) as one option. A skip never sets it. A rule-based date ("1 week after approval") whose length the supplier has agreed is not commercial and may be proposed; a trigger the supplier does not control is asked |
| Reader, release gate, client name, signers, recipient | Never drafted and never dropped. The field stays open, the gate blocks, no pack file is written, and the hand-over names what the person must answer (for signers, "client to name at signing" is an allowed answer) |

## 6. Cover email

To a reviewer: a subject line (what it is and what you ask: "<programme> scope and deck, for your review before <client>"), a greeting line ("Hi <first name>", the reviewer's name checked against the To address), then five parts in this order, plain text. The subject and the greeting are not numbered parts.

1. One sentence: the ask (review, approve, forward).
2. Links and attachments, one line each with what the reader does with it.
3. Where things stand: one line per project in the status words (a Later phase project carries its label).
4. What the client must supply, and any meeting to propose.
5. The release gate, if any, and "nothing has gone to <client> yet" when true. Sign-off with the person's first name.

No internal shorthand the reviewer has not seen, no status the pack does not use.

To the client directly (including a note confirming what changed after they rejected or changed something): subject naming the decision ("<programme>: scope for your sign-off"); one sentence on what you ask them to sign and by when; the attachments and links; a line answering each question the client asked (or "to discuss at the meeting"); the one or two things they must supply; how to respond (reply, tick the doc, or sign); the meeting if one is set. No internal status, release gate or reviewer names.

## 7. Recording decisions

The ledger lives in the brief. At hand-over, copy the locked lines with the date into the project's decision record or memory, if it keeps one: what was chosen, what was dropped, and any dependency on a person. Do not record what a connector returned.
