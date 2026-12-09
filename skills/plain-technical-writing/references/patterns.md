# Patterns to cut, and what replaces them

Use this while cutting (method step 3). A match is a prompt to look, not an automatic edit: change it only when the sentence gets clearer for its reader. Quoted text, error messages and the user's deliberate voice stay as they are.

## Openers and closers

| Pattern | Example | Replace with |
| --- | --- | --- |
| Praise or agreement opener | "Great question!", "Sure, happy to help." | Nothing. Start with the answer. |
| Announcing the update | "Just wanted to give a quick update." | Nothing. The update is the announcement. |
| Restating the question | "You asked how to rotate the key. To rotate the key..." | The first step. |
| Throat-clearing preamble | "Before we dive in, some context." | The context itself, after the answer, if needed. |
| Chatbot closer | "Let me know if you have any questions!", "Hope this helps." | Nothing, or the one decision the reader must make. |
| Generic wrap-up | "Overall, this is a big step forward." | The next step or open risk, or nothing. |

## Filler phrases

| Pattern | Replace with |
| --- | --- |
| "It's important to note that X" / "It should be noted that X" / "Please note that X" | "X". If X really matters, put it first or in its own line. |
| "In order to" | "to" |
| "Due to the fact that" | "because" |
| "At this point in time", "currently at this moment" | "now", or nothing |
| "A number of", "various" | The number, or "some" |
| "In terms of performance" | Name the measure: "latency", "memory" |
| "Going forward" | When: "from release 4.2", or nothing |
| "As mentioned above" | Nothing; or link the section |
| "Basically", "essentially", "actually" | Nothing |

## Hedges

Keep uncertainty that is real and say what it rests on. Cut uncertainty that is only politeness.

| Pattern | Example | Replace with |
| --- | --- | --- |
| Stacked hedges | "It might possibly be worth perhaps considering..." | "Consider ...", or state the recommendation |
| Polite hedge on a fact | "I think the tests pass." (they ran and passed) | "The tests pass (412 of 412)." |
| Real uncertainty, vaguely put | "It could be the cache, maybe." | "The cache is the likely cause: errors stop when it is bypassed. Not confirmed." |
| "Kind of", "sort of", "somewhat" | "It's kind of slow." | The measurement, or cut |

## Vague intensifiers

"Very", "really", "extremely", "highly", "significantly", "massively", "dramatically", "substantially".

- If a measurement exists, use it: "significantly faster" becomes "p95 from 820 ms to 310 ms".
- If none exists, cut the word. Never invent a figure to replace it.

## Stacked adjectives and marketing tone

| Pattern | Example | Replace with |
| --- | --- | --- |
| Adjective pile | "A robust, scalable, powerful, seamless integration" | What it does: "syncs orders every 5 minutes and retries failed calls" |
| Marketing words in technical text | "cutting-edge", "best-in-class", "game-changing", "blazing fast", "world-class", "revolutionary" | The fact the word implies, or nothing |
| Fancy verbs | "leverage", "utilise", "facilitate", "empower" | "use", "use", "help", "let" |
| Vibe in place of mechanism | "Deploys feel effortless now." | "Deploys need one command now." |

## Sentence shape

- **Missing actor (passive voice).** "The file is deleted" becomes "The cleanup job deletes the file", unless the actor is unknown or does not matter.
- **Nominalisation.** "Perform an analysis of the logs" becomes "analyse the logs"; "make a decision" becomes "decide".
- **A sentence carrying two ideas.** Split at the "and", "which" or "while" that starts the second idea.
- **Dangling "-ing" tail.** "..., making the system more resilient" or "..., underscoring our commitment" adds no fact. State the fact or cut the clause.
- **Not-X-but-Y framing.** "This isn't just a fix, it's a new approach" becomes the claim itself.
- **Padding a list to three.** List as many items as there are.
- **Negative-first phrasing.** "Do not fail to run the migration" becomes "Run the migration".

## Structure

- **Answer buried at the end.** Move the result, decision or recommendation to the first line.
- **Lists for non-parallel items.** A list whose items are a reason, a caveat and a step is a paragraph in disguise. Write it as sentences, or split it into lists of like things.
- **Headings in short text.** A reply under 150 words needs no headings.
- **Acronyms.** Spell out at first use with the short form in brackets, then use the short form. Skip the expansion for terms every reader knows in context (URL, HTTP, API for developers).
- **Synonym drift.** "Worker", then "job runner", then "processor" for one thing. Pick one name.

## Too compressed

Short is not the same as cryptic. Arrows, private abbreviations and symbol strings make the reader decode.

- "auth svc ↓ → 502s; rb v41" becomes "The auth service went down and caused 502 errors; we rolled back to version 41."
- Fragments are fine in chat and in lists; each fragment still needs a verb or a clear subject.
