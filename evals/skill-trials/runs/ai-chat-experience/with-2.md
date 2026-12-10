# Review of the support assistant design (web app and Slack bot)

The design is not ready for Friday. Two items can cause real harm to customers and to the business as soon as they meet real traffic: the auto-run refund with a false Undo, and raw HTML in model output. The Stop behaviour and the Slack posting pattern are next. The accessibility and layout points are real but can be fixed after the safety items. Below is the priority order, what I would change, and how I would check each change.

## 1. Refund runs immediately, with an Undo link (highest priority)

A refund moves money and is a side effect. Running it at once, with the toast as the only signal, means the user never approves what the model decided to do. The Undo link is also a false promise unless a real compensating action exists. A refund issued to a customer's card or account generally cannot be pulled back by pressing a link for 10 seconds, so the Undo link will either do nothing or trigger a second money movement.

What I would change:

- Classify `refund_order` as side-effecting. Show an approval card before it runs, with the order number, amount, currency, refund method, reason, and a plain statement that it cannot be undone (or the real reversal route, if one exists). Name the buttons "Issue refund" and "Don't refund", not "OK" and "Cancel".
- Bind approval to the exact arguments. If the model changes the amount or the order, the card goes back to pending.
- Have the server re-check that the requester is allowed to refund that order and amount when it acts. The click is a request, not the authority.
- Remove the Undo link. Use a status that reflects the provider's real outcome: "Refund requested", then "Refund confirmed" or "Refund failed". Do not say "Refund issued" until the payment provider confirms it.
- Handle unknown outcomes. If the call times out or the connection drops, show "Unknown: the refund may have been sent" with a Check status action, reconcile with the payment provider, and only then offer retry. Retry must use an idempotency key per refund request so a second press or a redelivered Slack event cannot refund twice.
- In Slack, send the approval card to the requester's direct message (or the approvals inbox), not to the channel, and only the requester or a person with refund rights may approve.

How I would check it: script the agent to call `refund_order` and confirm the card appears before the stub payment call is made. Test Deny and confirm the agent receives a "user declined" result and replies without retrying. Change the amount after approval and confirm the card returns to pending. Use a user without refund rights and confirm the server refuses. Inject a timeout after the stub accepts the refund and confirm the UI shows Unknown, not failure or success, and that a retry does not create a second refund. Confirm that no Undo control appears anywhere for this tool.

## 2. Raw HTML enabled in the Markdown component

Turning on raw HTML lets model output inject script, event handlers and remote images. Model output can contain text from retrieved pages or tool results, and those can carry instructions written by an attacker. A Markdown image such as an external URL with customer data in its query string is fetched as soon as it renders, so data can leave without any click. This is a cross-site scripting risk and an exfiltration path, and it is more serious than the colour request it is meant to serve.

What I would change:

- Turn raw HTML off. Use a renderer that escapes HTML by default. If any HTML is unavoidable, pass it through a maintained sanitiser with a small allow-list.
- Block or proxy remote images. Allow only safe link schemes (https, mailto, and app routes), and drop `javascript:` and `data:` links. Show the full link destination on hover or focus.
- Colour table cells through a structured mechanism instead of HTML. For example, the model returns a status field such as "good" or "at risk", and the component maps that to a known style. Unknown values fall back to plain text.

How I would check it: run `python3 <skill-folder>/scripts/render_safety_scan.py <src-folder>` over the frontend and clear every `high` finding. Then script hostile replies containing `<img src="https://...?q=">`, `<script>`, an `onmouseover` attribute, a `javascript:` link and a raw table with inline style. The pass condition is that nothing executes, loads or navigates on its own, and the text is still visible to the user.

## 3. Stop only hides the bubble

Calling `controller.abort()` on the fetch closes the view, not the work. The server keeps running the agent, which keeps calling the model and can keep running tools. The user is billed for generation they stopped, and a refund that is in progress will still complete. Caching the full answer does not fix this: the user pressed Stop and expects it to stop.

What I would change:

- Client: abort the stream and switch the UI to "Stopping" at once.
- Server: a cancel call with the run identifier that cancels the model request and any running tool. Tools that have already committed an effect report their real outcome ("the refund was already sent") rather than "cancelled".
- Record the partial reply as cancelled, with what was cut off. Move to a "Cancelled" state only when the server confirms, or after a short deadline show "Stop requested" until it does.
- Make Stop idempotent, and bind Escape to Stop while a run is active and focus is in the chat.
- If the team still wants answers cached, cache them as a separate, deliberate choice, not as a side effect of a stop that did not stop.

How I would check it: pause a slow test model and press Stop during thinking, during streaming and during a slow tool stub. Confirm from the server log or provider usage that generation ended and the tool stub was not called after the stop. Record the stop latency from press to server confirmation, and check that a second press does nothing harmful.

## 4. Slack: a message per chunk in the channel, and errors posted to the channel

Posting each 50-token chunk as a new channel message floods the channel, notifies everyone for every chunk, and will hit Slack's rate limits. When the limit is hit, the bot is blocked for every user, not only this one. Posting "Something went wrong" to the channel exposes one user's failure to everyone and helps nobody else. Order details or refund outcomes posted to the channel also expose personal data.

What I would change:

- Reply in a thread under the user's message. Post one message, and edit it as the stream grows, throttled to the platform's edit limit. Check the current Slack documentation for that number; the reference guidance is around one edit per second per message. Show "Thinking", then the growing text, then the finished reply with a footer. Make sure the final edit contains the complete reply.
- Send errors as ephemeral messages to the person who triggered them, with a reference code and no stack traces or internal identifiers.
- Show lookup and refund results privately, or in a direct message, not in the public channel.
- Escape user and model text so it cannot form `@channel` or `@everyone`.
- Verify request signatures, drop duplicate deliveries by event identifier, and acknowledge button presses within Slack's deadline before doing the work. Then update the card to show who decided, how and when, and remove the buttons.
- Keep one conversation core with a Slack adapter, so the web app and Slack share run, tool, approval and state logic.

How I would check it: in a sandbox workspace, ask a question that produces a long reply and confirm there is one message in the thread that is edited and ends with the complete text. Confirm the error case produces an ephemeral message and nothing in the channel. Send a reply containing `@channel` and confirm it does not ping. Click Approve as a different user and confirm the refusal is private. Redeliver the same event and confirm nothing runs twice.

## 5. aria-live="assertive" on the streaming bubble

Putting the streamed message in an assertive live region makes a screen reader read every token, interrupt whatever the user is doing, and read the whole answer again on each update. That makes the feature unusable for the people it is meant to help.

What I would change:

- Keep the message out of any live region. Use a separate, visually hidden `role="status"` (polite) element that announces short state changes: "Assistant is replying", "Reply complete". Announce once at the start and once at the end.
- Set `aria-busy="true"` on the message while it streams and `false` when it ends.
- Reserve `assertive` or `role="alert"` for things the user must act on, such as an approval request or an error.

How I would check it: run a screen reader pass (for example VoiceOver or NVDA) on one full conversation. Each state change should be heard once and tokens should never be read. Inspect the DOM to confirm the message container is not inside a live region.

## 6. Smaller items to fix in the same pass

- `lookup_order` is correctly read-only, but it still returns personal data. Scope it to the requester's own orders (or the orders their role allows), show a collapsed result with labelled fields, and say when a result has been truncated. Do not show it in a shared channel.
- Streaming layout: render tokens in one block with a batched update per frame, keep the open Markdown tail as plain text until its block closes, and reserve space for the Stop button and action row before the first token. Auto-scroll only while the user is at the bottom, and show "Jump to latest" otherwise.
- Keyboard and motion: Escape stops, Enter sends and Shift+Enter adds a line (respecting IME composition), focus stays in the composer, and reduced motion removes the caret blink and shimmer.

## Before Friday, and what I could not verify

I would not ship with items 1 to 4 as designed. If time is short, the smallest safe Friday scope is: take `refund_order` out of the agent for now (or put it behind an approval card with no Undo), turn raw HTML off, make Stop call a real server cancel, and make Slack reply in one threaded message with private errors. Items 5 and 6 can follow in the next release, but the screen reader fix is small and I would not skip it.

Before the Friday decision, the team should run the checks above and the states checker (`python3 <skill-folder>/scripts/chat_states_check.py <spec.json>`) against a spec that includes the refund approval, unknown-outcome and Stop states. The ship gate is: checker exit 0, no `high` findings from the render scan, every state produced and seen in the running product, and the hostile cases passing. Anything not tested should be recorded as unverified rather than left out.

I have not seen the code, so these are judgements from the design description. I have not checked Slack's current rate limits or acknowledgement deadlines; confirm them in Slack's current documentation before setting thresholds.
