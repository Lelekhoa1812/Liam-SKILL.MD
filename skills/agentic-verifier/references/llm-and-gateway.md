# LLM calls and gateways

## Verify SDK usage against the installed version

Model SDKs change names, options and defaults between releases. Before you write or change a call:

1. Find the installed version in the lock file or the package manifest.
2. Read the documentation or source that ships with that version, not a remembered example.
3. Check the latest published version. If the project is a major version behind, say so and recommend the upgrade with its migration notes.
4. Run the project's type checker and tests after the change. Most errors after an upgrade come from remembered names.

## Structured output

Ask for a schema, not for "JSON". Then validate the result against the same schema before it drives any action.

```python
from pydantic import BaseModel

class Refund(BaseModel):
    order_id: str
    amount_cents: int
    reason: str

raw = reply.text
refund = Refund.model_validate_json(raw)  # raises if the model drifted from the schema
```

```typescript
import { z } from "zod";
const Refund = z.object({ orderId: z.string(), amountCents: z.number().int(), reason: z.string() });
const refund = Refund.parse(JSON.parse(reply.text)); // throws on drift
```

On a validation error, retry once with the error message in the prompt. If the second attempt fails, stop and report. Do not loop.

## Tool calling

- Declare every tool with a name, a description and an input schema.
- Run the tool calls the model returns, feed the results back, and stop when the model returns a final answer or a limit is reached.
- Run independent tool calls in parallel only when they do not write to the same resource.
- Pass tool errors back as results, so the model can recover.

## Streaming

Stream to the user for responsiveness. Validate and act only on the complete output. Handle cancellation: when the user leaves, abort the request and the tool work it started.

## Timeouts, retries and errors

- Set a timeout on every call. Use a deadline that covers the whole turn, not only the network request.
- Retry only transient failures, such as rate limits, timeouts and provider overload. Back off with jitter, and honour any retry-after header.
- Do not retry validation errors or content refusals as if they were transient.
- Surface a clear error when a budget runs out, rather than a generic failure.

## Routing through a gateway

A gateway puts many providers behind one endpoint, with shared authentication, routing, budgets and logs. Use placeholders in code and configuration, and read the real values from the environment:

- `<GATEWAY_BASE_URL>`: the gateway's OpenAI-compatible base URL.
- `<GATEWAY_API_KEY>`: a gateway key, read from the environment, never written into code.
- `<provider>/<model>`: a model ID exactly as the gateway lists it.

List the models the gateway offers and pick from that list. Do not build a model ID by analogy with another one:

```bash
curl -fsS "$GATEWAY_BASE_URL/v1/models" -H "Authorization: Bearer $GATEWAY_API_KEY"
```

Make the model ID configuration, not code:

```python
import os
from openai import OpenAI

client = OpenAI(base_url=os.environ["GATEWAY_BASE_URL"], api_key=os.environ["GATEWAY_API_KEY"], timeout=30)
reply = client.chat.completions.create(model=os.environ["AGENT_MODEL"], messages=messages)
```

### Routing options

- **Order.** Prefer a provider order for cost or latency. Failover still happens if the first option fails.
- **Only.** Restrict a request to named providers, for data-residency or contract reasons. Failover then stays inside that list.
- **Sort.** Rank providers by one metric, such as price or latency, when that is the requirement.
- **Fallback models.** List alternatives after the primary model for outages.
- Add a routing option only when a stated requirement needs it.

### Keys, budgets and spend

- Use one key per service or environment, so each can be revoked alone.
- Set a budget on each key and an alert before the limit. A runaway loop then stops at the budget instead of at the invoice.
- Attach a tag or user identifier to each request so spend can be attributed. Tags report spend; they do not limit rates.
- Bring your own provider keys only when the gateway supports it and the contract requires it. Provider keys are then held by the gateway, and request authentication stays with the gateway key.

### Caching

Prompt caching reuses the provider's processed prompt prefix and cuts cost for repeated context. It is not a response cache: the model still runs, and the answer may differ. Cache only what you have checked for staleness.

### Virtual or named model configurations

When several services need the same routing and options, define a named configuration once in the gateway and reference it by name. Settings in the named configuration then apply everywhere it is used, which keeps routing out of application code.

### Observability

- Log each request's model, provider, latency, token usage, cost and outcome, with secrets removed.
- Check the gateway's request log after the first live call, and confirm which provider served it and whether a fallback ran.
- Use a typed decision or evaluation endpoint when you need a structured judgement from a model, instead of parsing free text.

### Coding agents

When a coding agent sends its own model traffic through a gateway, set the base URL and key in that agent's configuration, using the agent's documented variables. Check the agent's documentation for the exact names, and do not paste the key into a shared file.

## Verification checklist

- [ ] The model ID appears in the gateway's current model list.
- [ ] The SDK call matches the installed version's documentation.
- [ ] Output is validated against a schema before use.
- [ ] Every call has a timeout, and every loop has a limit.
- [ ] The key comes from the environment, and a budget and alert are set.
- [ ] One live call was made, if the user approved it, and its provider, usage and cost were checked.
