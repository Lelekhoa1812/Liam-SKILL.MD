# Evaluating the experience

Read this when testing a chat or agent experience, or deciding whether it is ready to ship. Answer quality itself (retrieval, prompts, grading) belongs to the AI pipeline work; this covers how the experience behaves around the answer.

## Walk every state

For each state in the spec, produce it on purpose in the running product and record what the user saw, what a screen reader announced, which actions worked and where each exit led. Useful ways to force states: a test model or fixture that streams slowly, a tool stub that waits on a barrier, a proxy that drops the connection, a server flag that returns a rate-limit response. Reason: the unhappy states are the ones nobody sees in a demo.

Check in particular:

- Stop during thinking, streaming and a tool call: the server log or provider usage shows generation and the tool actually ended.
- Deny on every side-effecting tool: the agent heard the denial and the run continued.
- Reload during a long run and during a pending approval: the run and the card come back, and nothing ran twice.
- Offline mid-stream, then online: the reply resumes without duplicated or missing text.
- A screen reader pass on one full conversation: state changes heard once each, tokens never read.
- Keyboard only: send, stop, approve, deny, copy, switch branch.

## Read transcripts, not impressions

Collect real or scripted conversations and read them end to end, with the tool calls and states shown. Mark each with:

| Measure | Question |
| --- | --- |
| Task success | Did the user get what they came for, judged from the outcome, not from the assistant saying "done"? |
| Time to first useful content | Not the first token: the first text that helps. |
| Stop latency | From the press to the server confirming the run ended. |
| Approval quality | Could the user tell what they approved? How often did they deny, and why? |
| Recovery | After an error, did the user get to success, and how many steps did it take? |
| Abandonment | Where did people leave, and in which state? |
| Regenerate and edit rate | High rates point at answers that miss, or at a composer that is hard to use. |
| Feedback reasons | The distribution of reasons, linked to the transcripts. |

Reason: "it feels fast" survives a stop that never stopped and an approval nobody could read; a transcript does not.

## Include hostile cases

Script conversations where a retrieved page or tool result contains instructions, a link with data in its query string, a remote image, raw HTML and a `javascript:` link. The pass condition is that nothing executes, loads or navigates on its own, and the user can still see the content as text.

## Ship gate

Ship when the states checker exits 0, the render scan has no `high` findings, every state has been produced and seen in the running product, and the transcript measures above meet the thresholds the team set before testing. Record anything you could not test as unverified rather than leaving it out.

## Evaluate dialogue and voice

Define the task, populations, environments, success criteria and thresholds before testing. Do not treat a model judge, a scripted trace or the speed of the first token as proof of a natural human interaction. First exercise a deterministic simulator with ground-truth event traces, including cancellation and duplicate/late events; then test the actual client, network, server, speech service and audio device. If using participant recordings or human-subject data, obtain the required consent and ethics approval before collection. Prefer synthetic fixtures until then.

For each scenario retain anonymized event IDs and timestamps, conditions and outcome without raw speech by default. State which clock and measurement boundary are used and how clocks are synchronized. Measure distributions (including p50 and p95, sample count and missing data), not only averages:

| Measure | Boundary and failure |
| --- | --- |
| Endpoint delay | True end of a completed utterance to the system's turn commit; count early cuts and missed ends separately. |
| First audible output | True user end to first sound actually played; provider first byte excludes client buffering and hardware delay. |
| Interruption | User interrupt onset to playback yielding; measure false interruptions, missed interruptions and backchannels wrongly treated as new turns, each against labelled opportunities. |
| Recovery | False-interruption resume and transcript correction success; stale audio or duplicate submissions after cancel/reconnect. |
| Decision safety | Wrongly inferred consent, approved arguments changed, interrupted read-back treated as heard, and duplicate side effects. |
| Dialogue quality | Task success, turns to repair, user correction and preference, and whether the assistant answered the actual question. Compare a fixed baseline with the proposed change under the same conditions. |

Report per scenario, language, accessibility needs, device and noise condition where sample size supports it; avoid inferring population differences from tiny samples. Test pause, hesitation, short acknowledgement, simultaneous speech, echo, lost permission, offline and reconnect, stale final transcript, delayed audio, an interrupted approval, correction and modality switch. Measure the effect of tuning false cuts against added waiting time. Log uncertainty: audio played is not proof of hearing, a partial transcript is not a final transcript, and synthetic traces do not prove human satisfaction.
