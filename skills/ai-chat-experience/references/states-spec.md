# The states spec

Read this when writing or fixing the states spec that `scripts/chat_states_check.py` checks. Write the spec before building screens: it is the contract between design, frontend and backend for what the user sees, hears and can do in each state.

## Contents

- Top-level fields
- State fields
- Tool fields
- What the checker reports
- Full example
- Declaring a state not applicable

## Top-level fields

| Field | Required | Meaning |
| --- | --- | --- |
| `surface` | no | Where the chat runs: `web`, `app`, or a platform name. Free text. |
| `start` | yes | The `id` of the state a new conversation opens in, usually an idle composer. |
| `states` | yes | List of state objects (below). |
| `tools` | no | List of tool objects (below). Leave it out only if the assistant has no tools. |
| `required_kinds` | no | Overrides the default list of state kinds the checker requires. `--require` on the command line overrides both. |
| `not_applicable` | no | Map of state kind to the reason it does not apply, for example `{"awaiting_approval": "no side-effecting tools"}`. |

Default required kinds: `thinking`, `streaming`, `tool_running`, `awaiting_approval`, `error`, `rate_limited`, `offline`, `cancelled`, `done`. Common spellings are accepted (`tool-running`, `waiting_for_approval`, `canceled`, `completed`).

## State fields

| Field | Meaning |
| --- | --- |
| `id` | Unique name. Several states may share a kind, for example one approval state per tool. |
| `kind` | One of the kinds above, or `idle`, or your own. Defaults to the `id`. |
| `visible` | What the user sees, in words. "Spinner" alone fails: an animation is not a state name, and people with motion reduced or low vision miss it. |
| `announcement` | What assistive technology hears when the state starts. Never the streamed text itself. |
| `live` | `polite` (default), `assertive` or `off`. Assertive is for failures and approvals only. |
| `actions` | Controls offered, as names (`"stop"`) or objects with a `name`. |
| `transitions` | List of `{"on": <event or action>, "to": <state id>}`. A stop transition adds `"cancels_server": true` once the server cancel exists. |
| `shows` | For approval states: what the card shows, for example `["tool", "arguments", "consequence"]`. Must include `arguments`. |
| `inbox` | For approval states of background tools: `true` when the request also appears in the approvals inbox. |
| `retry_after` | For rate-limited states: `true` when the UI shows when the user may retry. Otherwise the checker looks for a time in `visible`. |
| `no_retry_reason` | For failure states without retry: the reason, shown to the user, for example "the file is larger than the 20 MB limit". |

## Tool fields

| Field | Meaning |
| --- | --- |
| `name` | The tool's name. |
| `side_effects` | `true` or `false`, always stated. Reading data is `false`; sending, buying, deleting, writing or changing permissions is `true`. |
| `approval_state` | For side-effecting tools: the `id` of the approval state. |
| `running_state` | Optional: the `id` of the state shown while the tool runs. |
| `auto_approve` | `true` when the tool runs without asking. For side effects, requires a scoped `authorization_policy` and an `undo`; an undo alone is not consent. |
| `authorization_policy` | Non-placeholder description of who granted advance authorization, its action and scope, and how it can be revoked. The checker cannot verify a grant actually exists. |
| `undo` | How the action is reversed and for how long, for example "moves the label back; 10 minutes". |
| `background` | `true` when the agent may call the tool while the user is not watching the chat. |

## What the checker reports

| Rule | Meaning |
| --- | --- |
| `missing-state`, `not-applicable` | A required kind is absent, or declared not applicable without a reason or against the tool list. |
| `visible`, `not-distinct` | A state has no words, only an animation, or looks or sounds like a state of another kind. |
| `announcement`, `live` | A required state is silent, reads the streamed text, or is assertive for routine progress. |
| `stop`, `stop-server` | Thinking, streaming or tool running has no stop to a cancelled state, or the stop only closes the client stream. |
| `retry`, `rate-limit` | A failure has no retry and no reason, or a rate limit does not say when. |
| `approval`, `deny`, `inbox`, `tool` | A side-effecting tool lacks a readable approval, a deny path, an inbox entry, an undo, or a stated side-effect flag. |
| `dead-end`, `trap`, `unreachable`, `transition`, `start`, `duplicate-id` | Graph faults: no way out, no way back to rest, not reachable from start, unknown targets. |

A pass means the contract is complete. It does not prove the code follows it; test the running UI against the spec as described in `evaluation.md`.

## Full example

A web assistant with one read-only tool and one tool that sends email:

```json
{
  "surface": "web",
  "start": "idle",
  "states": [
    {"id": "idle", "kind": "idle", "visible": "Empty composer with the hint 'Ask about your orders'",
     "actions": ["send"], "transitions": [{"on": "send", "to": "thinking"}]},
    {"id": "thinking", "kind": "thinking", "visible": "Thinking, with seconds elapsed and a Stop button",
     "announcement": "Assistant is working", "actions": ["stop"],
     "transitions": [{"on": "first_token", "to": "streaming"}, {"on": "tool_call", "to": "searching"},
                     {"on": "tool_proposed", "to": "approve_email"},
                     {"on": "stop", "to": "cancelled", "cancels_server": true},
                     {"on": "error", "to": "error"}, {"on": "rate_limited", "to": "rate_limited"},
                     {"on": "offline", "to": "offline"}]},
    {"id": "streaming", "kind": "streaming", "visible": "Reply text grows below the question; Stop stays in place",
     "announcement": "Assistant is replying", "actions": ["stop"],
     "transitions": [{"on": "complete", "to": "done"}, {"on": "stop", "to": "cancelled", "cancels_server": true},
                     {"on": "tool_call", "to": "searching"}, {"on": "tool_proposed", "to": "approve_email"},
                     {"on": "error", "to": "error"}, {"on": "offline", "to": "offline"}]},
    {"id": "searching", "kind": "tool_running", "visible": "Card: Searching help articles for the query shown",
     "announcement": "Searching help articles", "actions": ["stop"],
     "transitions": [{"on": "tool_result", "to": "streaming"}, {"on": "stop", "to": "cancelled", "cancels_server": true},
                     {"on": "error", "to": "error"}]},
    {"id": "approve_email", "kind": "awaiting_approval",
     "visible": "Card: Send this email? Recipients, subject and full body shown, with Approve and Deny",
     "announcement": "Approval needed: send an email to 3 recipients", "live": "assertive",
     "shows": ["tool", "arguments", "consequence"], "actions": ["approve", "deny"],
     "transitions": [{"on": "approve", "to": "sending_email"}, {"on": "deny", "to": "streaming"}]},
    {"id": "sending_email", "kind": "tool_running", "visible": "Card: Sending email to 3 recipients",
     "announcement": "Sending email", "actions": ["stop"],
     "transitions": [{"on": "tool_result", "to": "streaming"}, {"on": "stop", "to": "cancelled", "cancels_server": true},
                     {"on": "error", "to": "error"}]},
    {"id": "error", "kind": "error", "visible": "Reply failed: the model service did not answer. Your message is kept.",
     "announcement": "Reply failed", "live": "assertive", "actions": ["retry", "dismiss"],
     "transitions": [{"on": "retry", "to": "thinking"}, {"on": "dismiss", "to": "idle"}]},
    {"id": "rate_limited", "kind": "rate_limited", "visible": "Too many requests. You can try again in {seconds} seconds.",
     "announcement": "Rate limited, try again shortly", "retry_after": true, "actions": ["retry", "dismiss"],
     "transitions": [{"on": "retry", "to": "thinking"}, {"on": "dismiss", "to": "idle"}]},
    {"id": "offline", "kind": "offline", "visible": "You are offline. Your draft is saved; review and send it when reconnected.",
     "announcement": "Offline, message saved", "actions": ["retry"],
     "transitions": [{"on": "online", "to": "idle"}, {"on": "retry", "to": "thinking"}, {"on": "dismiss", "to": "idle"}]},
    {"id": "cancelled", "kind": "cancelled", "visible": "Partial reply kept and labelled Stopped",
     "announcement": "Reply stopped", "actions": ["regenerate", "edit"],
     "transitions": [{"on": "regenerate", "to": "thinking"}, {"on": "send", "to": "thinking"}]},
    {"id": "done", "kind": "done", "visible": "Reply with Copy, Retry, Quote and feedback; time and cost in the footer",
     "announcement": "Reply complete", "actions": ["copy", "retry", "quote", "feedback"],
     "transitions": [{"on": "send", "to": "thinking"}, {"on": "retry", "to": "thinking"}]}
  ],
  "tools": [
    {"name": "search_help", "side_effects": false, "running_state": "searching"},
    {"name": "send_email", "side_effects": true, "approval_state": "approve_email", "running_state": "sending_email"}
  ]
}
```

Notes on the example:

- Deny goes to `streaming`: the agent is told the user declined and replies, rather than hanging on a card nobody will answer again.
- `cancelled` and `done` have exits, so the user can always send again.
- The approval state is assertive because the run cannot continue until the user acts; routine progress stays polite.

## Declaring a state not applicable

A plain question-and-answer assistant with no tools can declare the tool states not applicable:

```json
"not_applicable": {
  "tool_running": "the assistant has no tools",
  "awaiting_approval": "the assistant has no tools"
}
```

The checker refuses the declaration when the spec still lists tools, or lists a side-effecting tool that is not auto-approved. Keep the reason honest: it is the record of why a state was left out.
