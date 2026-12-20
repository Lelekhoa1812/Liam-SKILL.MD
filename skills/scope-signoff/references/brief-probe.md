# Brief probe

Read this before generating anything, and again whenever the person's request is vague, short or full of judgement words.

## Contents

1. Why a prompt is not a brief
2. Evidence first
3. The probe loop
4. Question quality rules
5. Turning subjective words into checks
6. Blind-spot lenses
7. Reader test before anything leaves

## 1. Why a prompt is not a brief

"Make it professional, not too long, and clear for the client" names no reader, no decision, no length and no test. Two agents will produce two different packs from it, and neither will know what the person left out. The person running the pack (the conductor) usually knows the answers but has not said them, because they feel obvious or have not been asked. The probe's job is to pull them out before the first draft, not to discover them after the client reads it.

## 2. Evidence first

Never ask what you can find. Before the first question, read the saved deck, the document, any doc copy, earlier decisions, the call notes, the email thread with the client and the previous version of this pack. Fill `assets/brief-template.md` from them. Mark each field `known` and name the source, `inferred` where you guessed, or `unknown`. Why: a question the person can answer by pointing at a file wastes their time and teaches them to answer loosely.

## 3. The probe loop

1. Run `python3 scripts/brief_check.py <brief>`. The output lists every blocking field.
2. Group the blockers into one question call of at most four questions. Order them by what the other answers depend on: reader and decision first, then content, then delivery.
3. Build every option from what you found. Name the file, line or earlier message that suggests it. Put your best guess first with "(Recommended)" and give each option's consequence in one line.
4. Write each answer into the brief and mark the field `confirmed`. If an answer opens a new unknown, add or reopen the field and ask again.
5. Repeat until the checker prints READY. Do not draft while it prints NOT READY.
6. Read the brief back as two sentences: who is reading, and what they will decide. If you cannot say it, the brief is not ready, whatever the checker says.

An answer that contradicts the evidence is not a reason to stop. Say what you found, ask which is right, and record both the decision and the date.

## 4. Question quality rules

- **Contextual.** Cite what you saw ("the deck marks one step as finishing; the document says two") instead of asking in the abstract.
- **Closed with a way out.** Give two to four concrete options. The tool adds a free-text choice; do not add your own "Other".
- **One decision per question.** A question with "and" in it is two questions.
- **Ask the consequence, not the preference.** "Keep the cut-off numbers?" is weaker than "The cut-offs are in 3 places; executives rarely use them. Cut them, keep them in an appendix, or keep them?"
- **Probe what is missing, not only what is unclear.** Ask about the exclusions, dependencies, costs and who approves, even when the person did not mention them.
- **Finish with the open question.** After the structured rounds, ask once: what would make you pull this back after sending? Record the answer as a risk.
- **Stop when the gate passes.** More questions after READY are noise.

## 5. Turning subjective words into checks

When the person uses a judgement word, do not accept it. Ask for the measure behind it, with options drawn from their own past files.

| They say | Ask for | Example options |
| --- | --- | --- |
| short, modest, not too long | A page or slide count | 3 pages, 5 pages, summary plus appendix |
| professional | A reference they already like | Match the last pack, match a named deck, plain letter style |
| simple, clear | The reader's expertise | Non-technical director, delivery manager, technical lead |
| high quality | Which failure they fear most | A wrong number, a stale count, a layout fault, a missed ask |
| complete | The boundary | Every project, only the two for sign-off, only changes since last time |
| soon, quickly | A date or a rule | A calendar date, one week after approval |
| not too technical | What to cut first | Numbers and caps, field lists, vendor mechanics |

## 6. Blind-spot lenses

After the brief passes, look at it once through each lens and add a field or a question if the lens finds a gap.

- **The client's executive.** What will they ask in the first minute? Does the pack answer it?
- **The client's operator.** What will they have to do next, and do they know how and by when?
- **Delivery.** Is every "done when" something the team can demonstrate today?
- **Commercial.** Does any line promise cost, credits or dates the supplier has not agreed internally?
- **Change since last time.** What did the client see before that differs now, and is the difference labelled?
- **Sensitivity.** Is anything internal, personal or unreleased visible in a file, a filename, a footnote or a slide note?
- **Dependency on a person.** Is the release waiting on someone's decision that the pack assumes is made?

## 7. Reader test before anything leaves

After the pack is generated, act as the client's executive and write the five questions they would ask. Check each is answered in the pack. Put the ones that are not to the person in one question call, with options to answer in the pack, answer in the cover email, or leave for the meeting. Then run the consistency pass in SKILL.md. Only then hand over.
