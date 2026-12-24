# Tool calls, approvals and undo

Read this when designing tool-call cards, approve and deny, the approvals inbox for background agents, undo, or what to show when an outcome is unknown.

## Contents

- Classify every tool
- The tool-call card
- The approval card
- Deny is a real path
- The approvals inbox
- Undo and irreversible actions
- Unknown outcomes

## Classify every tool

Mark each tool read-only or side-effecting before designing its card. Side effects include sending a message, spending money, creating, changing or deleting records, changing permissions, and calling an outside service that acts. Reason: approval belongs to effects, and a tool with no stated class ends up auto-approved by default.

A read-only tool can still leak: a search that sends the user's private text to an outside service is a side effect on their privacy. Classify by consequence, not by HTTP verb.

## The tool-call card

- **Header:** a plain-language action and target ("Searching help articles for 'refund window'"), not only the function name. Reason: `search_kb` tells a user nothing.
- **Status:** running, done with duration, failed with the reason, cancelled. Each in words, with an icon as a second cue.
- **Arguments and result:** collapsed by default, readable when expanded: labelled fields, not raw JSON. Raw JSON is a secondary "Show raw" toggle for people who debug. Reason: most users want the outcome; a few need the detail.
- **Large results:** say the result was truncated and how big it was. Reason: a silently cut result reads as complete.
- **Groups:** several calls in a row collapse to one line ("Ran 4 searches, 1 failed") that expands. A failure opens its own row. Reason: a wall of cards buries the answer, but a failure must not hide.
- **Secrets:** never show tokens, keys or hidden system text in arguments or results; mask them at the server, not in CSS.

## The approval card

Show, before the user decides:

- the action in plain words and its target: "Send this email to 3 people";
- every argument a careful person would check: recipients, subject and body; amount, currency and account; file path and whether it overwrites;
- the consequence, including whether it can be undone and for how long;
- who or what asked for it, when the request came from a document or another agent.

Rules:

- Buttons name the action ("Send email", "Don't send"), not "OK" and "Cancel". Reason: a vague button is approved without reading.
- Approval binds the exact arguments and version shown. If the agent changes anything, the card returns to pending. The server re-checks the user's authority when it acts. Reason: the click is a request; the server is where authority is decided.
- Let the user edit arguments where that is safe (for example fix a recipient), and show the edited version as what will run.
- Approvals expire after a stated time, and the card says so. Reason: an approval clicked a day later may act on a changed world.
- Batch approvals ("Approve all 12") show a summary of what differs between them and allow approving a subset.

## Deny is a real path

When the user denies, the agent receives a result saying the user declined, with the reason if given, and the run continues: the agent replies, offers an alternative or asks what to do. Reason: a deny that leaves the run hanging forces the user to start again, and a deny that the agent never hears invites it to try the same call again. The server keeps the denied action blocked for that request whatever the model does next.

## The approvals inbox

Background agents work while the user is elsewhere, so their approval requests need a home outside the chat:

- One row per pending decision: the action, target, the run it belongs to, when it was asked, and when it expires. Blocked runs first.
- Approving from the inbox opens or shows the same approval card; never a bare "Approve" button on a row without the arguments.
- Notify once through the user's chosen channel when a decision is needed, and do not repeat until something changes. Reason: a stream of pings trains people to approve without reading.
- When the decision is answered elsewhere (another tab, another device, a teammate), the row updates to show who answered and how.
- The run waits durably on the server; it does not depend on a browser being open.

## Undo and irreversible actions

- Offer Undo only when a real compensating action exists: restore the deleted item from trash, move the label back, cancel the scheduled send within its delay. State the window ("Undo within 30 seconds").
- For actions that cannot be undone (an email delivered, a payment settled, a message posted to a public channel), say so on the approval card, and do not show an Undo link afterwards. Reason: an Undo that cannot undo is worse than none.
- A delayed send is a practical undo: hold outgoing messages for a few seconds with a visible countdown and Cancel.
- Auto-approve a side effect only under a user-granted, action-specific and scoped policy, and only where a genuine undo exists; show and allow revocation of the grant. A described undo is never authorization. The checker can require a policy description but cannot establish that the user granted it or that undo works.

## Unknown outcomes

A timeout, a dropped connection or a stop during a write can leave the effect unknown. Show "Unknown: the request may have been sent" with a "Check status" action, reconcile with the system that owns the effect, and only then offer retry. Reason: retrying an unknown write is how users get charged twice.
