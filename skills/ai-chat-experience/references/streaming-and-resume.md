# Streaming, stop and resume

Read this when building streaming, the stop control, reconnect, offline handling, rate limits or resume after reload.

## Contents

- Render the stream without jumps
- Follow the reader, not the stream
- Stop, end to end
- Resume after reload or reconnect
- Offline and rate limits
- Time and cost

## Render the stream without jumps

- Append into one block per message and batch updates to one paint per animation frame. Reason: re-rendering the whole transcript per token drops frames on long chats and slow phones.
- Parse Markdown incrementally or render the open tail as plain text until the block closes. Reason: a half-received table or code fence otherwise flickers between layouts.
- Reserve the controls' space before the first token: the Stop button, the message action row and the tool card header keep fixed positions. Reason: a control that moves while the user reaches for it gets the wrong click.
- Give tool cards and citations a placeholder of their final height where you know it. Reason: a card that expands after it appears pushes the text the user is reading.
- Show "Thinking" as words plus elapsed seconds, driven by real events, not a timer that fakes progress. Reason: invented progress lies when the run stalls, and elapsed time tells the user whether to wait.
- Under reduced motion, drop caret blinking, shimmer and per-word fade; show the text as it arrives. Reason: motion is decoration here, and some users get ill from it.

## Follow the reader, not the stream

- Auto-scroll only while the user is at the end of the transcript. When they scroll up, stop following and show a "Jump to latest" control with a count of new content. Reason: snapping to the bottom on every token makes earlier text unreadable.
- When older history loads above, keep the element the user was reading in the same place on screen. Reason: a prepend that shifts the view loses their place.
- Keep focus where the user put it. A new token never moves focus. Reason: focus jumps strand keyboard and screen reader users.

## Stop, end to end

Stop is a request to the server, not a hidden spinner. Build all five steps:

1. **Client:** abort the stream reader (for example with an `AbortController`) and switch the UI to "Stopping" at once. Reason: the user needs instant acknowledgement even though the server takes a moment.
2. **Server cancel:** call a cancel endpoint or send a cancel message with the run identifier. The server requests cancellation of the model and each cancellable tool, then reconciles their outcomes. Reason: a closed socket often does not reach the model call; the provider keeps generating and charges for it, and a tool keeps acting.
3. **Tool boundary:** a tool that has already committed an effect cannot be "stopped". Report its real outcome ("the email was already sent") instead of implying it was cancelled. Reason: the user must know what actually happened.
4. **Record:** store the partial reply marked as stopped, with what was cut off. Reason: the next turn and the history must agree on what the user saw.
5. **Confirm:** move to the cancelled state only when the server confirms the stop, or after a short deadline, saying "Stop requested" if unconfirmed. Reason: "Stopped" is a claim about the server, so only the server can make it.

Make stop idempotent: a second press, or a stop that arrives after completion, does nothing harmful. Bind Escape to stop while a run is active and the focus is in the chat.

## Resume after reload or reconnect

- Give each run an identifier and store its state on the server: status, the reply so far, tool calls and pending approvals. Reason: client memory dies with the tab.
- Number the events in the stream and let the client reconnect from the last event it saw (for example with the `Last-Event-ID` header on server-sent events, or a cursor parameter on a socket). Reason: a reconnect that replays from the start duplicates text; one that resumes from "now" loses it.
- On page load, look for active runs in the conversation and reattach to them. Reason: the user who closed the laptop expects the answer to be there, or still coming.
- History renders passively: replaying an old tool card never re-runs the tool, and an old approval card shows its recorded answer. Reason: replay that executes repeats side effects.
- If two tabs show the same conversation, both reflect one server state; an approval answered in one tab closes in the other. Reason: two answers to one approval is a race with a real cost.

## Offline and rate limits

- Detect offline from failed requests as well as the browser's online flag. Keep the draft and any queued message and say so in words. On reconnection resume a previously authorized stream; send a queued message only if the user explicitly chose automatic sending or confirms it now. Reason: the flag is unreliable, and losing a long prompt is the worst outcome.
- On a rate limit, read the retry time the server sends (for example a `Retry-After` header), show it as a countdown, and enable Retry when it ends. Reason: "try again later" leaves the user guessing and hammering the button.
- Separate "you sent too many requests" from "the service is overloaded" and from "you have used your plan's quota". Each has a different action: wait, retry later, or upgrade.
- Never retry a request that may have caused a side effect without checking its outcome first. Reason: a blind retry after a timeout can send the email twice.

## Time and cost

- Show time to first token and total time from measurements, and cost or token counts as reported by the provider, with units. Reason: people decide whether to wait or to use a cheaper mode from these numbers.
- Mark estimates as estimates, and show missing data as unknown, not zero. Reason: a wrong zero is worse than a dash.
- Put cost where someone pays: per message for paid usage, per run for agents, and a running total in long sessions. Leave it out where it distracts and nobody pays per use.
