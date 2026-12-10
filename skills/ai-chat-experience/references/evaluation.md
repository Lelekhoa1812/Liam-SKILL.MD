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
