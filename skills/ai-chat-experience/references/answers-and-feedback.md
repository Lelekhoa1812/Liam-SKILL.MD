# Answers, citations, branches and feedback

Read this when building citations, the "not found" reply, edit and regenerate, message actions, feedback or cost display on a reply.

## Citations that can be checked

- Each citation points to the exact passage: the document, its version or date, and the location (page, heading anchor, line range or timestamp). Opening it scrolls to and highlights the quoted text. Reason: a link to a 40-page PDF cannot be checked, so nobody checks it.
- Place the marker next to the claim it supports, not in a pile at the end. Reason: the reader needs to know which sentence each source backs.
- Show a short quote of the supporting passage on hover or focus, reachable by keyboard and touch.
- If the source is one the user cannot open (no access, deleted, changed since), say so on the citation rather than linking to an error page.
- Never render a citation the retrieval step did not return. Validate every citation marker against the retrieved set at render time and drop or flag the rest. Reason: models invent plausible references.

## Say "I couldn't find it"

When retrieval returns nothing relevant, or the sources disagree, the reply says so plainly and offers a next step: rephrase, widen the search, or ask a person. Keep three cases apart in the UI: nothing found, no access to what might answer it, and the search itself failed. Reason: a fluent answer with no source looks the same as a grounded one, and "no results" must not hide a broken index.

## Edit and regenerate with branches

- Editing a sent message creates a new branch from that point; regenerating creates a sibling reply. Keep the old branches. Reason: people want to compare, and losing a good answer to a regenerate is a common complaint.
- Show a branch switcher on the message ("2 of 3") with previous and next controls and an accessible label. Reason: hidden branches confuse people when the transcript changes under them.
- The rest of the conversation follows the selected branch; say so when switching would hide later messages.
- Regenerating never re-runs a side-effecting tool without a new approval. Reason: a retry of "book the flight" must not book two flights.
- Store branches on the server with the conversation, not in client memory.

## Message actions

| Action | Behaviour |
| --- | --- |
| Copy | Copies the text as Markdown, with code blocks intact; a second option copies plain text. Confirms with a short "Copied" status, announced politely. |
| Copy code | On each code block, copies only that block. |
| Retry | Regenerates this reply as a new branch (see above). |
| Quote | Inserts the selected passage into the composer as a quote and moves focus there. |
| Edit | On the user's own messages, opens the text in place; Escape cancels. |
| Share | Creates a link only after showing what will be visible and to whom. |

Keep actions in a fixed row that does not move while text streams. Show them on hover and keyboard focus on desktop, and always on touch screens. Every icon button has a text label for assistive technology.

## Feedback that carries a reason

- Thumbs up and down are a start, not the record. After a thumbs down, offer a few reason chips (wrong, outdated, unsafe, did not follow instructions, too long, broken formatting) and an optional comment. Reason: a bare thumbs down cannot be acted on.
- Attach the conversation and message identifiers, the model and prompt version, and the retrieved sources to the feedback record. Reason: the team must be able to replay the case.
- Say what happens to the feedback and whether a person may read the conversation. Ask before attaching the full transcript where privacy rules require it.
- Never block the next message on the feedback form.
- Feed feedback into the evaluation set described in [evaluation.md](evaluation.md); a reason with no follow-up teaches users to stop giving it.

## Cost and latency on a reply

Show, where it helps the user decide: time taken, tokens or cost as reported, and the model or mode used. Put it in a quiet footer or a details popover, with units, estimates marked as estimates and unknowns shown as unknown.
