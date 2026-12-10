# Review of the support assistant design, before Friday

The design is not ready to ship as written. Two items (the refund flow and the Slack behaviour) could cause money loss or a customer data leak in front of a channel full of people, so they need changing before anything else. The list below is in priority order, with a check for each.

## 1. Refunds run immediately with a 10-second Undo toast

A refund moves money. Running it straight away, with no confirmation and no approval, means the model can refund on a misread or on text it has been manipulated into acting on (for example, a note on an order or a customer message). An Undo link does not undo a refund. Once the payment provider has accepted it, reversing it is a second financial action that can fail, can take days, and may not be possible at all. Ten seconds also disappears if the user closes the tab or misses the toast.

What I would change: the agent should propose the refund, and the server should only execute it after an explicit confirmation from an authorised person, showing the order, the amount and the reason. Add server-side limits (amount ceiling, one refund per order, a per-user or per-day cap) and an audit record. Use an idempotency key on the refund call so a retry or a repeated question cannot refund twice. If the team insists on a fast path, limit it to small amounts and keep the confirmation for anything above a threshold.

How to check: a test where the model asks for a refund and the tool is not executed until confirmation; a test that a second identical request produces one refund at the provider (use the provider's test mode); a test with a malicious order note that tries to trigger a refund, which must not execute; and a review of the audit log for one end-to-end refund.

## 2. Customer data and authorisation, especially in Slack

Neither lookup_order nor refund_order says how the order is tied to the person asking. As written, the agent could look up or refund any order ID a user types in (broken object-level authorisation). In Slack the problem is worse: the bot posts into a channel, so every order detail it returns is visible to everyone in that channel. Its "Something went wrong" message in the channel may also expose internal error detail.

What I would change: resolve the requester to a verified customer account before any tool runs (web session for the web app, a linked account for Slack). Restrict lookup and refund to orders that belong to that account, and enforce this in the tool layer, not in the prompt. In Slack, do not return order details in a public channel; reply by DM, or in an ephemeral message, or require the user to be linked first. Keep error messages generic and log the detail server-side.

How to check: tests that a user cannot read or refund another customer's order by ID; a Slack test in a staging workspace that confirms no order data appears in a channel; and a review of the error path so nothing internal reaches the user.

## 3. Raw HTML enabled in the Markdown component

Enabling raw HTML so the model can colour table cells lets model output inject HTML, scripts or event handlers into the page. The model's output can be shaped by user input and by order data, so this is a cross-site scripting risk in the web app, and possibly in any other surface that reuses the component. Colour is not worth that risk.

What I would change: turn raw HTML off. If the cell colouring is needed, have the model return structured data (for example a status field such as "good" or "bad") and map that to a fixed CSS class in your own code. Sanitise and restrict links as well.

How to check: a test that feeds in markup such as script tags, img onerror handlers and javascript: links, and confirms none of it renders or runs; and a check that the colour feature still works through the structured-field route.

## 4. Stop button does not stop the agent, and the answer cache

Calling controller.abort() ends the browser's fetch, but the server keeps running the agent. The user sees the bubble vanish, but the agent may still call refund_order after they pressed Stop. That is the worst case of item 1: the user believes nothing happened, and a refund goes through. The cache is a related concern. If it is keyed only by the question text, one customer's answer could be served to another customer, and it may hold personal order details. A cached answer that the user chose to stop is also confusing.

What I would change: propagate cancellation to the server (for example, a request ID the client can cancel, or a server-side run status). Check for cancellation before every tool call, and never execute a side-effecting tool after a stop. Key any cache by customer ID and request, expire it quickly, and do not cache anything that includes order details or tool results with side effects. Do not hide the partial answer silently; show that it was stopped.

How to check: a test that stops mid-run with a pending refund and confirms no refund is issued; a test that two different customers asking the same question receive their own answers; and a check of cache keys and expiry.

## 5. Accessibility: aria-live="assertive" on a streaming bubble

With assertive live regions, a screen reader will try to announce every token as it arrives. Users will hear fragments and constant interruptions, and what they are doing gets cut off. Hiding the bubble on Stop also removes content the user may have been reading, and a stop control with no clear label or focus management is hard to find without sight.

What I would change: keep the streaming bubble quiet (aria-live="off" or no live region while streaming, with aria-busy set), then announce the finished answer once in a polite live region. Give the Stop button a clear accessible name and move focus to the final answer when the stream ends. Leave the partial text visible after Stop, with a note that it was stopped.

How to check: test with VoiceOver and NVDA on the web app, and confirm the answer is read once, in full, and that Stop is announced and reachable by keyboard.

## 6. Slack: one message per 50-token chunk, and failures posted publicly

Posting each 50-token chunk as a new channel message will flood the channel, hit Slack's rate limits (posting to a channel is limited to roughly one message per second per channel, and the bot will be throttled or dropped), and make the thread unreadable. Doing it in a public channel also means partial answers are visible to everyone. Posting "Something went wrong" to the channel adds noise and may reveal failures to other customers.

What I would change: post one placeholder message in the thread and update it with chat.update as text arrives, throttled to stay within limits, or simply post one final reply once the answer is complete. Keep failures to the requesting user (ephemeral or DM) with a generic message.

How to check: a test in a staging workspace that measures message count per request and stays within Slack's rate limits under a long answer; and a failure-injection test confirming the failure goes only to the requester.

## Summary of what to do before Friday

If time is short, do these first: turn off or confirm-gate refund_order, enforce per-customer authorisation on both tools, turn off raw HTML in the Markdown component, and keep order details out of Slack channels. Then fix the Stop behaviour and cache scoping, then the screen reader behaviour, then the Slack message flow. Each fix should come with the test named above, and the release should not go out until the refund, authorisation and XSS checks pass in staging.
