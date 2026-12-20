# Brief probe

Read this before generating anything, and again whenever the person's request is vague, short or full of judgement words.

## Contents

1. Why a prompt is not a brief
2. Evidence first
3. The grilling loop
4. Question quality rules
5. Handling answers
6. Turning subjective words into checks
7. Blind-spot lenses
8. Reader test before anything leaves

## 1. Why a prompt is not a brief

"Make it professional, not too long, and clear for the client" names no reader, no decision, no length and no test. Two agents will produce two different packs from it, and neither will know what the person left out. The conductor usually knows the answers but has not said them, because they feel obvious or have not been asked. The probe pulls them out before the first draft, not after the client reads it.

## 2. Evidence first

Never ask what you can find. Before the first question, read every source listed in SKILL.md step 1 and fill `assets/brief-template.md` from them. Mark each field `known` and end it with `(source: ...)`, `inferred` where you guessed, or `unknown`. Why: a question the person can answer by pointing at a file wastes their time and teaches them to answer loosely.

- **Pasted notes.** If the person pastes notes, list every colleague or internal name in them and ask whether each joins the `never-send` field. `none` is not accepted while a note names one; the gate cannot see notes, so you check this before the lock.
- **A mode that leaves a file untouched** (deck-only, document-only, email-only): brief fields that cannot affect the output are marked `[na]` with the reason, so the gate does not demand them. Never `na` for `client`, `mode`, `seen`, `audience`, `outputs`, `style`, `never-send`, `release-gate`, `handoff`, `decision`, `projects`, `costs`, `signers` or `dates`: write the answer instead (for example `signers: no signature, information deck`).

## 3. The grilling loop

The rounds in this section are the grill rounds. They all come before round 1 of decision-interview.md (reconcile), which handles what the diff turned up, except in a refresh or a returned pack, where the reconcile questions join the first grilling call (decision-interview.md section 2).

1. Run `python3 scripts/brief_check.py <brief> --today <YYYY-MM-DD>`. It lists every blocking field and every open decision.
2. Sort the blockers into two kinds.
   - **Decisions** only the person can make: reader, signers, release gate, dates allowed, costs and anything commercial, what to cut, who reviews. Ask these as closed questions; never propose a cost, price, credit or date the supplier has not agreed. A signer the client has not named is the client's choice, not the conductor's: write `client to name at signing` once the person has chosen that (the gate accepts it; it is never your default), add a question to the client in the cover email, and never pick between candidates.
   - **Content** you can draft from evidence (a done-when line only where a source states the check; otherwise ask it): done-when lines, exclusions, risks and client asks. A front summary, when one is wanted, is drafted from the signed text or the evidence but is asked on its own (decision-interview.md section 5), never batched. Draft only what a source supports; when no source supports a content field, ask it as its own question (one per decision, grouped at most four to a call, each call counting as a round), and if five rounds still leave fields open (after merging the questions), write them into the hand-over; no pack file is written until the gate prints READY (SKILL.md step 9); open steps, step names and step IDs that no source names are asked for, never invented. Draft each from the evidence and ask the person to confirm the draft, using an option preview where the tool has one: "Use as drafted (Recommended)", "Edit" (they type the change), "Drop it". Why: an open question about exclusions gets a shrug; a drafted list gets corrections. Batch them: one question whose preview lists every drafted content field (done-when, exclusions, risks, asks), with "Use all as drafted (Recommended)" and "Edit" (they name the field and the change). That keeps a 15-blocker brief to two or three rounds.
3. Group into one question call of at most four questions (the tool's limit). Order by dependency: reader and decision first, then the reconcile questions of a refresh (decision-interview.md section 2), then content, then delivery; any that do not fit go to the next call, sent after the answers, never a fifth question. "Join the first grilling call" means they are asked in the first call that has room.
4. Put conflicts between precedence levels (a reference file against the house rules, a client request against a never-send rule, a reviewer's edit against the person's) in the first round. Build every option from what you found. Name the file, slide or earlier message behind it. Put your best guess first with "(Recommended)" and give each option's consequence in one line.
5. Write each answer into the brief (field marked `confirmed`) and into the decision ledger. If an answer opens a new unknown, add it and ask in the next round.
6. Repeat until the only blockers left are ledger lines marked `proposed`, `skipped` or `open`. Those are settled in the lock question (SKILL.md step 6), which opens with the brief read back as two sentences: who is reading and what they will decide.

**Stop rules.** Stop asking when the checker prints READY, the decision interview (SKILL.md step 5) is done and the lock question (step 6) is answered. Ask no question whose answer would not change a file. If the person says "just draft it", draft wording and layout from the recommended options (steps, IDs and checks that no source names are still asked; the reader, release gate, client name, signers and recipient are never drafted (decision-interview.md section 5); costs, credits, prices and dates the supplier has not agreed, which stay open until they answer), mark each such ledger line `proposed`, and go straight to the lock question; their click there is what locks them (record the option's label or the person's own words after `->` on each locked line, not a summary). Three rounds before the lock is typical; more than five means the questions are too fine: merge them.

## 4. Question quality rules

- **Contextual.** Cite what you saw ("the wave deck marks one step as finishing; the document says two") instead of asking in the abstract. The person may see only the question dialog, so each question names the items it is about.
- **Closed with a way out.** Two to four concrete options. The tool adds a free-text choice; do not add your own "Other". For a name, address or other fact only the person has (client name, signers), offer the candidates found in the files (a letterhead, an email thread, a previous pack) as options; never invent one.
- **One decision per question.** A question with "and" in it is two questions.
- **Ask the consequence, not the preference.** "Keep the cut-off numbers?" is weaker than "The cut-offs are in 3 places; executives rarely use them. Cut them, keep them in an appendix, or keep them?"
- **Probe what is missing, not only what is unclear.** Exclusions, dependencies, costs, signers and who approves, even when the person did not mention them.
- **Use previews for things the person must see.** Email wording, a slide layout, a table shape: show it in the option preview so the choice is made on the real text.
- **Finish with the open question.** In the last round before the lock, ask once: what would make you pull this back after sending? (two to four options built from the pack's own risks, plus the tool's free-text choice) Record the answer as a risk.
- **Name the tool.** Use the agent's structured question tool, for example `AskUserQuestion` in Claude Code or `AskQuestion` in Cursor. Without one, ask the same questions in one short chat message, numbered, with the options listed, and wait.

## 5. Handling answers

**Ledger line states.** This is the one definition; other files point here.

| State | Meaning | How it gets there |
| --- | --- | --- |
| `open` | Not yet answered | Raised by the diff, the brief or the person |
| `proposed` | Your wording, reading or default, waiting for the lock | You wrote it, or the person said "you decide" |
| `confirmed` | The person picked an option or gave a fact during grilling | A click or typed answer before the lock call |
| `skipped` | The person skipped the question | Section 5 table, "Skips a question" |
| `locked` | Settled in the lock call | The exact label of an option clicked in the lock call, or the person's own words typed there as the answer (record them after `->`); never your own reading |
| `dropped` | Left out of the pack with a reason | The person drops it in their own words, or it is skipped at the lock and the skip table (decision-interview.md section 5) says that kind of item may drop |
| `superseded`, ending `(by Dn)` | Replaced by a later answer | A later answer contradicts an unlocked or locked one |

A `confirmed` line that changes what the client is told (a status, scope, date, recipient, rename, removal) stays `proposed` until the lock question asks it once.

| The person | Do |
| --- | --- |
| Picks an option | (the lock call lists a confirmed line to be confirmed again only if it changes what the client is told) Record it `confirmed` in the ledger with the files it changes and the date (it becomes `locked` only in the lock call, with the clicked option's label), and `proposed` if it changes what the client is told (a status, scope, date, recipient, rename, removal): that stays `proposed` until the lock question, which asks it once (decision-interview.md section 5). |
| Skips a question | Record it `skipped`. A skip is not a yes. Ask it once more in the next round with one line on why it matters. Skipped twice: it gets its own question in the lock call, your proposed default first (an item with no default, such as costs, gets the skip-table option first instead). What happens if they skip it there too depends on the item: decision-interview.md section 5, "What a skip does at the lock". |
| Contradicts an earlier answer that is not yet locked | The later answer supersedes the earlier: record both (the earlier as `superseded (by Dn)`) and show the change in the lock call |
| Types free text that matches an option | Record their words, lock it. |
| Types free text that matches no option | Read it as an instruction. Record their words. One clear reading: record it `proposed` with your reading beside their words; the lock question confirms it. Two readings: ask one follow-up question naming both. Never lock your own reading. |
| Answers a different question, or adds a request | Record the new request as its own ledger line. Re-ask the original if it still matters. |
| Asks for something no tool can do (change a doc's sharing, attach a file), or that needs a fact you lack (an address, a name) | Say so plainly, name what is missing, give the steps they take, and offer the nearest thing you can do. The line stays `open` until the fact arrives (at the lock, a share or send the person must do themselves becomes `dropped (person's action)`); if it changes no file (a share, a send), mark it `dropped` with "(person's action)" and name it in the hand-over. |
| Says "you decide" or "whatever" | A delegated answer, not a decision (the gate refuses it as the answer). Record the recommended options as `proposed` lines and ask the lock question to confirm them. Commercial items stay open. |
| Says "draft it first", "do not send" | That beats any option label. Return the text in the chat as a copyable block; create a draft in their mail client only if they named it ("draft it in Outlook"). Send nothing. |
| Contradicts the evidence | Say what you found, ask which is right, and record the decision with its date. Never silently keep both. |
| Changes an earlier locked answer | Mark the old line `[superseded]` ending with `(by Dn)`, add the new line, and check every file the old line changed. |

## 6. Turning subjective words into checks

When the person uses a judgement word, do not accept it. Ask for the measure behind it, with options drawn from their own past files.

| They say | Ask for | Example options |
| --- | --- | --- |
| short, modest, not too long | A page or slide count (in a follow-up, propose a size instead: revisions.md section 5) | 3 pages, 5 pages, summary plus appendix |
| professional | A reference they already like | Match the last pack, match a named deck, plain letter style |
| simple, clear | The reader's expertise | Non-technical director, delivery manager, technical lead |
| high quality | Which failure they fear most | A wrong number, a stale count, a layout fault, a missed ask |
| complete | The boundary | Every project, only the ones for sign-off, only changes since last time |
| soon, quickly | A date or a rule | A calendar date, one week after approval (only if the supplier has agreed the length) |
| normal, fine, standard | An example sentence from a pack they sent and liked | Quote the last cover email, a named deck's opening line |
| not too technical | What to cut first | Numbers and caps, field lists, vendor mechanics |
| harmonise, consistent | Which file wins | The newest deck, the document, ask per difference |

## 7. Blind-spot lenses

After the brief passes, look at it once through each lens and add a ledger line or a question if the lens finds a gap.

- **The client's executive.** What will they ask in the first minute? Does the pack answer it?
- **The client's operator.** What will they do next, and do they know how and by when?
- **Delivery.** Is every "done when" something the team can demonstrate today? Which status did nobody see working?
- **Commercial.** Does any line promise cost, credits, hours or dates the supplier has not agreed internally?
- **Change since last time.** What did the client see before that differs now, and is the difference labelled?
- **Sensitivity.** Is anything internal, personal, another client's, or unreleased visible in a file, a file name, a footnote, a slide note or document properties?
- **Dependency on a person.** Is the release waiting on someone's decision that the pack assumes is made?
- **Time.** Has any date in the pack already passed?
- **Two signers.** If more than one person signs, does each get what they need, and does any request one makes break a rule the other (or the house) set?

## 8. Reader test before anything leaves

After the pack is generated, act as the client's executive and write the five questions they would ask. Check each is answered in the pack. Put the unanswered ones to the person in one question call, with options to answer in the pack, answer in the cover email, or leave for the meeting. Then run the consistency pass in SKILL.md step 10. Only then hand over.
