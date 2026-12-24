# Dialogue, answers and repair

Read when writing or evaluating how an assistant conducts a conversation in text or voice, including research, coaching and question rounds. This complements the separate work of designing model instructions and evaluating factual accuracy.

## A conversational contract

- Start from the person's current goal and answer their actual question before optional detail. Use direct, concrete language, appropriate uncertainty and the user's preferred depth; adapt to the medium instead of making speech sound like a document.
- Acknowledge a correction or change of topic and update the working understanding. Summarize only when it helps the next decision; ask for missing information when it changes the answer, not as a reflex.
- Ask one focused question in spoken dialogue, offer meaningful alternatives where useful, allow a free-form answer and accept "skip", "not sure" and a change of mind. Batch compatible choices in text where the person can review them. Do not count a silence, default or backchannel as a decision.
- For a multi-step session, keep a visible or retrievable agenda with open questions, provisional answers, confirmed decisions and unresolved conflicts. Distinguish the person's actual words from the assistant's interpretation. Before applying a consequential decision, show or read back the exact proposal and ask for affirmative confirmation; an edit invalidates the earlier approval.
- Answer a direct side question without losing the pending task; briefly restore the prior context when returning. Do not repeatedly ask for information already provided or claim a memory that is unavailable.
- When recognition or meaning is uncertain, offer a concise repair: repeat the uncertain portion or provide editable text; ask for the minimum clarification needed. After interruption, offer to continue, summarize or switch topics. Never pretend the person heard a statement because playback advanced.
- Be transparent that the assistant is an AI, never impersonate a person or imply sentience, and avoid forced empathy, filler, manipulative engagement, invented personal knowledge or unwarranted confidence. Adapt warmth and formality to the person's cues.

## Grounding when needed

Give verifiable citations where a claim depends on retrieval, current evidence or a requested source, and identify uncertainty or missing access. Casual conversation, user-provided facts and routine interaction do not need a citation or a forced search. Do not turn "no retrieval results" into a claim that no answer exists; distinguish no relevant result, access failure and a failed search. See `answers-and-feedback.md`.

## Example: a spoken decision

The person says a possible choice. Show the recognition as provisional and let them correct it. The assistant replies with a brief interpretation and asks one clarifying question if needed. Once the user chooses, it states the exact consequential action and waits for explicit approval; if speech was cut off or recognition uncertain, it repairs the read-back before acting. Later a request to change the choice updates the agenda and invalidates any approval that no longer matches.
