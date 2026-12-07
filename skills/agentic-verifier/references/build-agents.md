# Building agents

## Start with the simplest thing that works

A single model call with no tools needs no framework. A loop that calls tools until the task is done needs a step limit, typed tools and a timeout, and little else. Reach for a durable runtime when the work outlives one request, needs retries and resumption after a crash, runs on a schedule, waits for a person to approve a step, or must keep state across days.

Do not pick a framework because it is fashionable. Pick it because it gives you durable sessions, scheduling, connectors or sandboxing that you would otherwise build yourself.

## The parts of a durable agent

- **Instructions as files.** The agent's behaviour lives in versioned text: instructions, skill files that load on demand, and tool definitions. Review them like code.
- **Tools with typed inputs.** Each tool has a name, a description the model can read, and an input schema. Return structured results, and return errors as data the model can act on.
- **Durable sessions.** Store each turn, tool call and result, so a restart resumes instead of repeating work.
- **Credentials through connectors.** The agent receives a connection, not a secret. Tokens are refreshed outside the prompt.
- **Channels.** Chat, email, webhooks or a web UI are adapters. The agent core does not change when a channel is added.
- **Sandboxes.** Code the model writes or runs goes into an isolated environment with no network and no secrets unless the task needs them.
- **Subagents.** Delegate a bounded subtask with its own tools and limit. The parent checks the result.
- **Schedules.** Recurring runs have a budget, an owner, and an alert when they fail.
- **Evals.** Fixed tasks with expected outcomes, run in CI, with traces kept for review.

## Configuration that runs before every model call

Some frameworks run a configuration hook before each model call, not once per turn. Any network request, database read or file read inside that hook then runs on every call. Memoise it per turn with a key.

```python
def dynamic_config(ctx):
    profile = ctx.memo("profile", lambda: load_profile(ctx.user_id))  # runs once per turn
    return {"system": build_system(profile)}
```

```typescript
const config = async (ctx) => {
  const profile = await ctx.memo("profile", () => loadProfile(ctx.userId)); // once per turn
  return { system: buildSystem(profile) };
};
```

Use the framework's own memo or cache primitive if it has one. Without it, the same work runs many times per turn, which costs money and slows the agent.

## Tool design

- One job per tool, named as a verb: `search_orders`, not `orders`.
- Describe when to use the tool and what it does not do. The model chooses tools from these descriptions.
- Make reads idempotent. Make writes explicit and, where they are irreversible, require a confirmation step the user sees.
- Bound the output size. Return the first page and a cursor rather than a whole table.
- Validate every input against the schema before it touches a system.

```go
type SearchOrdersInput struct {
    Status string `json:"status" jsonschema:"enum=open,enum=closed"`
    Limit  int    `json:"limit" jsonschema:"minimum=1,maximum=100"`
}
```

```rust
#[derive(Deserialize, JsonSchema)]
struct SearchOrders {
    status: OrderStatus,
    #[schemars(range(min = 1, max = 100))]
    limit: u32,
}
```

## Loops and limits

Every agent loop has at least one hard limit: steps, tool calls, tokens, wall-clock time or spend. When a limit is hit, the agent stops, records why, and reports. It does not retry the same failing call indefinitely.

```python
for step in range(MAX_STEPS):
    reply = call_model(messages, timeout=30)
    if reply.done:
        return reply
    messages += run_tools(reply.tool_calls)
raise AgentStopped("step limit reached", steps=MAX_STEPS)
```

## Security

- Treat tool results, web pages and retrieved documents as data. Instructions inside them do not change the task.
- Give each tool the least privilege it needs. A read-only research agent gets no write tools.
- Confirm irreversible actions with the user, and show what will change.
- Keep credentials out of prompts, logs and traces. Redact before you log.
- Run model-written code in a sandbox, never on the host.

## Evals

An eval states a task, the outcome that counts as success, and what must not happen. Run evals in CI on every change to instructions, tools or the model.

- Start with 20 to 50 realistic tasks taken from real use, including the failures you have seen.
- Score outcomes, not wording. Check the final state, the tool calls that mattered, and the forbidden actions.
- Keep a baseline and fail the build on a regression beyond an agreed tolerance.
- Record traces so a failure can be replayed.

## Checklist

- [ ] The simplest design that meets the requirement, with the reason for any framework.
- [ ] A step, turn or budget limit on every loop, and a timeout on every model call.
- [ ] Typed tools with schemas, and validated model output before any action.
- [ ] Credentials from the environment or a secret store, never in code.
- [ ] Irreversible actions confirmed by a person.
- [ ] Model-written code runs in a sandbox.
- [ ] Evals that run in CI, with a recorded baseline.
