# Chat platforms

Read this when building or reviewing an assistant that lives in a chat platform (for example Slack, Microsoft Teams, Discord, Telegram or Google Chat), alone or several at once. Platform limits change; check each platform's current documentation for the numbers before relying on them.

## Contents

- One core, one adapter per platform
- Threads and updating in place
- Cards with fallbacks
- Approvals on a platform
- Errors and private messages
- Rate limits and retries
- Checklist per platform

## One core, one adapter per platform

Keep the conversation logic (runs, tools, approvals, state) in one core that knows nothing about any platform. Each adapter does three jobs:

1. **Inbound:** verify the request signature, drop duplicate deliveries by event identifier, and turn the platform event into a core message (user, conversation, thread, text, attachments).
2. **Outbound:** turn core states into the platform's message form: post, update, card, private reply.
3. **Capabilities:** declare what the platform supports (editing messages, private messages, buttons, threads, message length, edit rate) so the core degrades instead of failing.

Reason: logic copied into each platform drifts, and the fourth platform then costs as much as the first. A multi-platform chat SDK can supply the adapters; if you do not use one, keep the same split by hand.

## Threads and updating in place

- Reply in a thread under the user's message in shared channels, and in the main conversation in direct messages. Reason: a channel is shared space; a long agent exchange at the top level buries everyone else's conversation.
- Post one message per reply and edit it as the stream grows, throttled to the platform's edit rate (often no more than about one edit per second per message). Reason: a new message per chunk floods the channel, triggers notifications for every chunk, and hits rate limits.
- Show state in the same message: "Thinking…", then the growing text, then the finished reply with a footer. Where editing is not supported, post a short holding message and one final message.
- Split replies that exceed the platform's length limit at paragraph or code-block boundaries, and number the parts.
- Use the platform's typing indicator only where it exists and only while work is happening.

## Cards with fallbacks

- Use the platform's rich layout (blocks, cards, embeds) for tool cards, approvals and citations, and always set the plain-text fallback field. Reason: notifications, screen readers, older clients and search show only the fallback.
- Keep cards small: the platform's limits on blocks, fields and characters are lower than a web page's.
- Convert Markdown to each platform's own markup in the adapter, and escape user and model text so it cannot form mentions such as `@channel` or `@everyone`. Reason: model output that pings a whole workspace is an incident.

## Approvals on a platform

- An approval card shows the same content as on the web: action, readable arguments, consequence, and named buttons.
- Check who clicked. Only the person who asked, or someone with the right role, can approve; everyone else gets a private "You can't approve this" reply. Reason: in a channel, anyone can press a button.
- Acknowledge the button press within the platform's deadline (some platforms expect a response within about three seconds), then do the work and update the card. Reason: a late acknowledgement shows the user an error even when the action later succeeds.
- After a decision, edit the card to show who decided, how and when, and remove the buttons. Reason: live buttons on a decided card invite a second, conflicting answer.
- Background approvals go to the user's direct messages or the product's approvals inbox, not to a busy channel.

## Errors and private messages

- Send errors, permission refusals and "I can't do that here" replies privately to the person who triggered them, using an ephemeral or direct message where the platform supports it. Reason: an error posted to the channel embarrasses the user and helps nobody else.
- Where the platform has no private message, reply in the thread with a short message and no mentions.
- Never post stack traces or internal identifiers to a channel. Log them with a reference code and show the code.

## Rate limits and retries

- Respect each platform's limits per channel, per workspace and per method, and read the retry time from its rate-limit response. Queue outbound messages per conversation. Reason: bursts from an agent loop hit limits that then block every user of the bot.
- Platforms redeliver events when your endpoint is slow or fails. Make inbound handling idempotent by event identifier, and acknowledge quickly before long work. Reason: a redelivered "send the report" event must not send it twice.
- Coalesce stream updates rather than dropping the final one: the last edit must always contain the complete reply.

## Checklist per platform

For each adapter, record:

| Question | Answer |
| --- | --- |
| Can the bot edit its own messages, and at what rate? | |
| Are there private (ephemeral) messages, and in which contexts? | |
| What is the message length limit and the card size limit? | |
| How are threads addressed? | |
| What is the acknowledgement deadline for button presses? | |
| How are signatures verified, and how are duplicate events detected? | |
| What are the rate limits for posting and editing? | |
| What does the plain-text fallback look like for each card? | |

Write a states spec for each surface (`"surface": "<platform>"`) and run the checker; the states are the same, but the visible text and actions differ per platform.
