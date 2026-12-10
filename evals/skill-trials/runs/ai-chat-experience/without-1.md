# Review of the support assistant design, in priority order

The design has several problems that could cause real financial, privacy and security harm, so I would not ship it on Friday as written. I would fix the first three before any release, and the rest before general availability.

## 1. The refund tool runs without confirmation

Item 3 lets the agent issue refunds straight away, with a 10-second "Undo" toast. A refund is a money movement. Once it reaches the payment provider it may not be reversible, so an Undo link that only works for 10 seconds gives a false sense of safety. The agent can also be steered by text it reads, such as customer messages, order notes or product content, so an automatic refund path is a fraud route.

What I would change:

- Make `refund_order` propose the refund and require an explicit confirmation step in the UI that shows the order, the amount, the currency and the reason. The server executes it only after that confirmation.
- Enforce limits on the server, not in the prompt: a maximum amount per refund and per day, a check that the order belongs to the authenticated customer, and an idempotency key so retries or double clicks cannot refund twice.
- Write an audit record for each refund with who asked, what the agent proposed, who confirmed and the provider's response.
- If an undo is kept, make it a compensating action that is only offered while the refund is still cancellable, and say so in the UI. Do not present it as a generic reversal.

How to check: run tests where the agent is given a tool call without a confirmation, and confirm the refund does not execute. Run a double-submit and a network-retry test and confirm one refund at most. Try a refund against another customer's order ID and confirm it is rejected server-side. Check the audit record exists for each attempt, including failed ones.

## 2. The Stop button does not stop the work

Item 2 aborts the browser fetch and hides the bubble, but the server keeps running the agent. The user believes the request is cancelled, while the agent may still call `refund_order` after the user pressed Stop. Caching the full answer for a later request also risks serving stale order data, and possibly another customer's data if the cache key is not scoped to the user.

What I would change:

- Propagate cancellation to the server: the agent stops before starting any new tool call, and the UI reports any side effect that already happened (for example, "Refund already issued").
- Scope the cache by authenticated user and order, with a short time-to-live, and do not cache anything that involves a write or a refund.
- Keep the bubble visible with a "Stopped" state rather than hiding it, so the user can see what was done.

How to check: during a test run, press Stop at several points, including during a tool call, and check the server logs to confirm no tool call starts after the stop. Check that the cache entry for user A is never returned to user B.

## 3. Refund and order data must be enforced on the server, for both tools

Item 4 describes `lookup_order` as read-only, which is correct for side effects, but it still returns personal and order data. The check that the order belongs to the requesting customer has to live in the tool itself, not in the system prompt. The same applies to Slack, where the bot identity may see more orders than the person asking.

How to check: call `lookup_order` with an order ID that belongs to a different customer, through both the web app and Slack, and confirm the result is refused.

## 4. Slack design floods and leaks the channel

Item 5 posts every 50-token chunk as a new channel message. This will flood the channel, hit Slack rate limits, and make the conversation hard to read. Posting to a public channel also exposes customer order details to everyone there. The "Something went wrong" message in the channel leaks an operational failure to all members, and it gives the user no reference to act on.

What I would change:

- Post one message per reply and update it with `chat.update` as the answer streams, or post the final answer only.
- Send the answer, order details and errors to the requester only, using an ephemeral message or a direct message, not to the channel.
- For failures, send the requester a short message with a reference ID and log the detail internally.
- Handle Slack events asynchronously so the bot acknowledges within Slack's time limit.

How to check: in a staging workspace, run a long answer and confirm the channel shows at most one bot message per reply. Force a rate-limit response and confirm the bot backs off. Confirm an order lookup is visible only to the requester.

## 5. Screen reader and stop-state accessibility

Item 1 sets `aria-live="assertive"` on the streaming bubble. This interrupts the screen reader on every token, which makes the answer unusable. Use `polite`, keep the live region updated only at sentence or completion boundaries, and set `aria-busy` while streaming. The Stop button needs a clear accessible name, and focus should not be lost when the bubble is removed. The 10-second Undo toast also needs to be announced, reachable by keyboard, and long enough to read and act on, or it should be extended or made persistent.

How to check: test with a screen reader (VoiceOver or NVDA) on a long reply, and check that it reads the answer once it completes. Test the Stop button and Undo control using the keyboard only.

## 6. Raw HTML in the Markdown renderer

Item 6 enables raw HTML so the model can colour table cells. Model output can contain text from untrusted sources, so this is a cross-site scripting risk in the web app: a crafted order note or message can produce script or image-handler markup. Colouring cells is a presentation need that does not justify raw HTML. Disable raw HTML, sanitise any output that remains, and if colour is needed, ask for a structured field (for example, a status enum) that the front end maps to a style. Slack does not render HTML, so this approach also needs a Slack-specific conversion to Slack's mrkdwn.

How to check: run a set of injection payloads (such as `<img src=x onerror=...>` and `<script>` tags) through the renderer, and confirm none execute and that the Content Security Policy blocks inline scripts.

## Other points before Friday

- There is no stated evaluation or monitoring. Before release, run a small set of scripted conversations covering refunds, lookups, stop, prompt injection and a cross-customer request, and record the results.
- The minimum safe release is: lookup only, with server-side authorisation, and refunds behind confirmation. Slack and streaming can ship after the checks above pass. If the team cannot meet that scope by Friday, I would delay the refund feature rather than the whole assistant.

I have not run any commands or tests here. These findings come from reading the design description alone, so each check above should be run against the real build.
