# Tool Approvals and Effect Boundaries

How to gate a model-requested tool action so that a human "yes" means exactly what the human saw, and why text filters on commands do not count as a control.

Apply when an agent can call tools that write, send, pay, delete, deploy or reach a privileged route, and when designing or reviewing the approval step for those calls.

## An approval binds four things

An approval is a record, not a flag. Store it with:

```yaml
approval:
  actor: "<principal the effect runs as: user id, service account, tenant>"
  target: "<exact resource: record id, path, account, recipient>"
  arguments: "<canonical form of the full argument set, or its hash>"
  version: "<resource version / ETag / tool schema version the human saw>"
  scope: single_use          # or a stated count and expiry
  approved_by: "<human principal>"
  expires_at: "<timestamp>"
```

- **Actor.** An approval granted to one user's session never authorises the same call run as another principal or a broader service credential.
- **Target.** "Delete this file" approved for one path does not cover a sibling path the model picks on retry.
- **Exact arguments.** Hash the canonicalised arguments (sorted keys, normalised paths, resolved ids). A changed amount, recipient, flag or filter is a new request.
- **Version.** Both the resource version and the tool's own definition. If the record changed, or the tool's description or schema changed after approval, the human approved something that no longer exists.

## Re-check at the moment of effect

Validate the approval inside the code path that performs the effect, immediately before it commits, not when the model proposes the call:

```text
model proposes call
  → show human: actor, target, arguments, consequence
  → store approval record
  ... time passes, retries, streaming, other tool calls ...
  → effect boundary: recompute actor, target, argument hash, current version
  → all match and not expired/used?  commit and mark used
  → otherwise: refuse, keep the effect blocked, ask again
```

Rules:

- Approval checked only at proposal time is a time-of-check / time-of-use gap; the model or another writer can change the inputs in between.
- Mark single-use approvals consumed in the same transaction as the effect, so a replayed or duplicated call cannot reuse them.
- A resumed session, replayed history or re-sent stream event never restores an approval that expired or was revoked.
- A declined or stale approval returns a structured refusal the model can act on ("declined by user; ask what to do instead"), and the block holds whatever the model tries next.
- Approval is not authorisation. The effect still passes the normal permission check for that actor and target; a human "yes" cannot grant access the actor does not have.

## Text-matching deny lists are not a security boundary

A filter that refuses a command or URL because its text contains a forbidden string is defence in depth at most. The same request has many spellings:

```text
blocked rule:    /admin/reset
gets through:    /admin/./reset
                 /admin//reset
                 /Admin/reset            (case-insensitive router)
                 /admin/%72eset          (decoded by the server)
                 /x/../admin/reset
                 "$BASE"/ad"min"/reset   (shell quoting and variables)
                 a script the agent writes, then runs
                 a different HTTP client or language runtime
```

Rules:

- Enforce the boundary where the effect happens: the service checks the caller's permission, the sandbox has no route to the privileged host, or the agent's credential simply lacks the scope.
- If a filter stays, normalise before matching (decode once, collapse dot and duplicate slashes, apply the router's case rules), test the spellings above, and document it as a convenience, not a control.
- Keep privileged tokens out of the agent's environment entirely. A deny list in front of a process that holds the admin token is one creative spelling away from use.

## Prohibit

```yaml
prohibit:
  - approval_without_bound_arguments_or_target
  - approval_checked_only_at_proposal_time
  - reusable_approval_without_count_and_expiry
  - approval_surviving_resource_or_tool_definition_change
  - text_deny_list_as_sole_guard_for_privileged_effect
  - privileged_credential_in_agent_environment
```

## Validation cases

Cover these before calling the gate done (see [validation-live.md](validation-live.md)):

- approved call commits once; a replay of the same call is refused
- same tool, changed argument after approval → refused
- resource version changed between approval and effect → refused
- tool description or schema changed after approval → refused
- approval for actor A used under actor B → refused
- every spelling in the deny-list table above reaches the real permission check and is refused there
