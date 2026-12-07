# Raw A2A calls

Use these only when the runner cannot run. The service speaks A2A 1.0 JSON-RPC over HTTPS.

- Discover the agent at `<PLANNER_URL>/.well-known/agent-card.json` (public, no token).
- Send every JSON-RPC call to `<PLANNER_URL>/a2a` with `Authorization: Bearer <token>`, `Content-Type: application/json` and `A2A-Version: 1.0`.

Submit a task without waiting (put the token in an environment variable, never inline):

```bash
curl -s -X POST "$PLANNER_URL/a2a" \
  -H "Authorization: Bearer $PLANNER_TOKEN" \
  -H "Content-Type: application/json" \
  -H "A2A-Version: 1.0" \
  --data @request.json
```

where `request.json` holds:

```json
{
  "jsonrpc": "2.0",
  "id": "1",
  "method": "SendMessage",
  "params": {
    "message": { "messageId": "<new uuid>", "role": "ROLE_USER", "parts": [{ "text": "<the task>" }] },
    "configuration": { "returnImmediately": true, "maxRounds": 2 }
  }
}
```

The response is `{"result": {"task": {...}}}`. Poll with `GetTask`, passing `{"id": "<task id>"}` as `params`; it returns the task directly. Wait until `status.state` is `TASK_STATE_COMPLETED`, `TASK_STATE_FAILED` or `TASK_STATE_CANCELED`. Read the artifacts from `result.artifacts` when the state is completed. Each artifact has a `name` and `parts[0].text`.

Limits: tasks over 200,000 estimated tokens are refused; only text parts are accepted. A task belongs to the caller that created it.
