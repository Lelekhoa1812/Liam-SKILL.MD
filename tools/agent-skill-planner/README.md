# Agent Skill Planner

An [A2A 1.0](https://a2a-protocol.org) agent that plans how an AI agent should use a library of skills. Send it a task of up to 200,000 tokens. A team of NVIDIA NIM agents reads every skill in the repository and returns a step-by-step plan: which skills to load, the exact moment to load each one, how they combine, and an objective gate for every step.

It is a durable planning session, not a single model call. A scout shortlists skills, a brief is assembled from the real skill texts, an architect drafts the plan, and a skeptic reviews it against the skills. The architect revises until the skeptic approves or the round budget runs out. Every turn is checkpointed in MongoDB, so an interrupted run resumes without repeating finished work. Every skill and reference in the final plan is checked against the catalogue; anything invented is repaired or the task fails.

## Call it

Discover the agent at `/.well-known/agent-card.json`, then send JSON-RPC to `/a2a` with a bearer token and the `A2A-Version: 1.0` header.

```bash
curl -s -X POST https://<deployment>/a2a \
  -H "Authorization: Bearer $PLANNER_TOKEN" \
  -H "Content-Type: application/json" \
  -H "A2A-Version: 1.0" \
  -d '{
    "jsonrpc": "2.0",
    "id": "1",
    "method": "SendMessage",
    "params": {
      "message": {
        "role": "ROLE_USER",
        "parts": [{ "text": "Describe the task in full: goal, constraints, repo, files, what done looks like." }]
      },
      "configuration": { "maxRounds": 2 }
    }
  }'
```

`SendMessage` waits up to about 45 seconds for the plan. If it is not finished, it returns the task in progress; poll with `GetTask` and `{"id": "<task id>"}`. Set `configuration.returnImmediately` to `true` to skip the wait entirely. `SendStreamingMessage` streams the task, each status change, and the artifacts as they are produced. `CancelTask` stops a running task.

`maxRounds` is 1 to 3 (default 2): how many architect and skeptic rounds are allowed before the best plan is returned.

## Chat on the landing page

The landing page has an "Ask the planner" section. A visitor describes a task in plain language, and a NIM chat model asks what the planner needs (the goal, constraints, repository, files, and what done looks like). When the visitor confirms, the model returns the finished request and the page offers "Send to the planner". The planning run then uses the same pipeline and artifacts as the A2A method.

- `POST /api/chat` takes `{ "messages": [{ "role": "user" | "assistant", "text": "..." }] }`, keeps the last 10 turns, limits each message to 2,000 characters, and streams the reply as plain text. The last message must come from the visitor.
- `POST /api/chat/plan` takes `{ "task": "..." }` and returns `202` with the task id. `GET /api/chat/plan?id=<task id>` returns the current state, and the plan once it is completed.
- The browser holds no planner token. Each browser gets a random `planner_visitor` cookie (HttpOnly, SameSite=Lax, 30 days), and that cookie owns its plans. Another browser gets the same `404` as for a missing task.
- Limits are per hashed client address: 30 chat turns an hour, and 5 plans a day. Plans are counted in MongoDB (`chat_limits`, expired by a TTL index). If MongoDB is unreachable, the counts fall back to memory for that instance, so a database outage does not block the chat.
- The chat needs at least one NIM key. Without one, both routes return `503`.

## What comes back

| Artifact | Contents |
| --- | --- |
| `agent-skill-plan.md` | The plan: mission, preserve and prohibit lists, the ordered skill loadout with when to load each skill, the step graph grouped into parallel waves, combination rules, verification, rejected skills, risks and open questions. |
| `agent-skill-plan.json` | The same plan as structured data, validated against the catalogue. |
| `trace.json` | Which role ran, on which model, how long each call took, the skeptic's decision, and any repairs. |

A plan the skeptic has not approved is still returned, with its confidence lowered and the open issues listed. It is never presented as approved.

## Limits and guarantees

- Requests over 200,000 estimated tokens are refused before any model call. The estimate is characters divided by 3.
- Only `text` and `data` parts are accepted. Files and URLs are refused.
- Tasks belong to the caller that created them. Another caller receives the same answer as for a missing task.
- An identical request for the same knowledge version and round budget is served from the cache for 48 hours, with no model calls.
- Sessions are kept for 30 days.

## Authentication

Callers authenticate with bearer tokens listed in `PLANNER_CLIENT_TOKENS` (comma-separated, each at least 24 characters). Only SHA-256 digests are compared, and a caller is identified by a short digest prefix. With no tokens configured, every request is refused. The agent card and `/api/health` are public; `/api/health` reports only counts and configuration flags, never values.

## Configuration

| Variable | Purpose |
| --- | --- |
| `NVIDIA_NIM_API_KEY_1` … `_9` | NIM keys. Keys are paced at 30 requests per minute each, rotated, and cooled down on failure, as in the profile app. |
| `NVIDIA_NIM_CHAT_URL` | Optional. Overrides the NIM chat endpoint, used to point at the local mock. |
| `MONGODB_URI` | Shared with the profile app. The planner uses its own database. |
| `MONGODB_DB` | Database name. Defaults to `agent_skill_planner`. |
| `PLANNER_CLIENT_TOKENS` | Caller bearer tokens. |
| `MONGODB_URI_TEST` | Tests only: enables the MongoDB integration suite. |

Model IDs are `nvidia/nemotron-3-ultra-550b-a55b` and `nvidia/nemotron-3.5-super-vl-120b-a12b`, the same ones the profile app uses.

## Develop and test

```bash
npm install
npm run build          # regenerates the skill catalogue, then builds the app
npm test               # unit and workflow tests (no database needed)
MONGODB_URI_TEST=mongodb://127.0.0.1:27017/ npm test   # adds the MongoDB integration suite
```

Live tests call real NVIDIA NIM and use quota, so they run only on demand. `NVIDIA_NIM_LIVE=1` enables them, and the first key is read from `NVIDIA_NIM_API_KEY_1`:

```bash
NVIDIA_NIM_LIVE=1 npx vitest run lib/nim/live.test.ts          # one smoke call per model
NVIDIA_NIM_LIVE=1 LIVE_PLAN_OUT=./live-plans npx vitest run lib/planner/live-plan.test.ts  # full sessions, plans written for review
```

The end-to-end check runs against a live server with a mock NIM:

```bash
node scripts/mock-nim.mjs                                   # mock NIM on 127.0.0.1:8787
NVIDIA_NIM_API_KEY_1=local-test-key-0000000000000000 \
NVIDIA_NIM_CHAT_URL=http://127.0.0.1:8787/v1/chat/completions \
PLANNER_CLIENT_TOKENS="$TOKEN_A,$TOKEN_B" MONGODB_URI=mongodb://127.0.0.1:27017/ \
npx next start -p 3200
PLANNER_URL=http://127.0.0.1:3200 PLANNER_TOKEN=$TOKEN_A PLANNER_TOKEN_B=$TOKEN_B \
MOCK_NIM_STATS=http://127.0.0.1:8787/stats node scripts/e2e.mjs
```

`scripts/e2e.mjs` checks discovery, authentication, the planning task and its artifacts, the cache, ownership, A2A version and method errors, the 200,000-token limit, streaming, and that model calls stay within the expected bound.

## Layout

- `scripts/build-catalog.mjs`: reads every `skills/*/SKILL.md` and its references into `src/generated/knowledge.json`.
- `lib/agents/prompts.ts`: the scout, architect, skeptic and repair roles.
- `lib/planner/pipeline.ts`: the planning phases, checkpoints and validation.
- `workflows/plan-session.ts`: the durable workflow (Vercel Workflow DevKit).
- `lib/a2a.ts`: JSON-RPC methods, the agent card, streaming and errors.
- `lib/nim/`: NIM key pool, pacing, model fallback and streaming. Ported from the profile app.
- `lib/db/client.ts`, `lib/store.ts`: MongoDB connection and the session and cache store. Ported from the profile app.

## Deploy

```bash
npx vercel deploy --prod --yes
```

Set the environment variables above in the Vercel project for production.
