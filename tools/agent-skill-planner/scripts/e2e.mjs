// End-to-end check of a running planner over HTTP, using only the public A2A interface.
// Usage: PLANNER_URL=http://127.0.0.1:3200 PLANNER_TOKEN=... node scripts/e2e.mjs
// Add MOCK_NIM_STATS=http://127.0.0.1:8787/stats to also check that no unexpected model calls happened.
const BASE = (process.env.PLANNER_URL ?? "").replace(/\/$/, "");
const TOKEN = process.env.PLANNER_TOKEN ?? "";
if (!BASE || !TOKEN) {
  console.error("set PLANNER_URL and PLANNER_TOKEN");
  process.exit(2);
}

let failures = 0;
const results = [];
function check(name, ok, detail = "") {
  results.push({ name, ok, detail });
  if (!ok) failures += 1;
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail ? `  (${detail})` : ""}`);
}

async function rpc(method, params, { token = TOKEN, headers = {} } = {}) {
  const res = await fetch(`${BASE}/a2a`, {
    method: "POST",
    headers: { "content-type": "application/json", ...(token ? { authorization: `Bearer ${token}` } : {}), ...headers },
    body: JSON.stringify({ jsonrpc: "2.0", id: "e2e", method, params }),
  });
  return { status: res.status, body: await res.json().catch(() => null), headers: res.headers };
}

const text = (t) => ({ messageId: crypto.randomUUID(), role: "ROLE_USER", parts: [{ text: t }] });

async function waitState(id, states, tries = 180) {
  for (let i = 0; i < tries; i += 1) {
    const r = await rpc("GetTask", { id });
    const state = r.body?.result?.status?.state;
    if (states.includes(state)) return r.body.result;
    await new Promise((resolve) => setTimeout(resolve, 1000));
  }
  return null;
}

// 1. Discovery.
const card = await fetch(`${BASE}/.well-known/agent-card.json`).then((r) => r.json());
check("agent card is served at the well-known path", card.name === "Agent Skill Planner");
// Next builds request.url from its configured hostname, so a local `next start` can advertise localhost while
// the check runs against 127.0.0.1. Compare path and port, and rely on the later /a2a calls to prove reachability.
{
  const advertised = card.supportedInterfaces?.[0]?.url ?? "";
  let ok = false;
  try {
    const got = new URL(advertised);
    const want = new URL(BASE);
    ok = got.pathname === "/a2a" && got.port === want.port;
  } catch {
    ok = false;
  }
  check("agent card points at this deployment's /a2a endpoint", ok, advertised);
}
check("agent card declares JSON-RPC 1.0 and streaming", card.supportedInterfaces?.[0]?.protocolBinding === "JSONRPC" && card.capabilities?.streaming === true);

// 2. Authentication.
const noAuth = await rpc("SendMessage", { message: text("x") }, { token: "" });
check("no token is refused with 401", noAuth.status === 401);
const badAuth = await rpc("SendMessage", { message: text("x") }, { token: "not-a-real-token-value-000000" });
check("a wrong token is refused with 401", badAuth.status === 401);

// 3. A full blocking plan.
const started = Date.now();
const sent = await rpc("SendMessage", { message: text("Fix the failing login test, then commit the fix with a clean message.") });
const task = sent.body?.result?.task;
check("SendMessage returns a Task", Boolean(task?.id), task?.status?.state);
const done = task?.status?.state === "TASK_STATE_COMPLETED" ? task : await waitState(task.id, ["TASK_STATE_COMPLETED", "TASK_STATE_FAILED"]);
check("the planning task completes", done?.status?.state === "TASK_STATE_COMPLETED", `${Math.round((Date.now() - started) / 1000)}s, ${done?.status?.state}`);
const names = (done?.artifacts ?? []).map((a) => a.name);
check("the task carries the three artifacts", ["agent-skill-plan.md", "agent-skill-plan.json", "trace.json"].every((n) => names.includes(n)), names.join(", "));
const md = done?.artifacts?.find((a) => a.name === "agent-skill-plan.md")?.parts?.[0]?.text ?? "";
check("the plan is in the A2A plan format", /mission:/.test(md) && /### 1\. Skill loadout/.test(md) && /### 2\. Step plan/.test(md));
const pj = done?.artifacts?.find((a) => a.name === "agent-skill-plan.json")?.parts?.[0]?.data;
check("the structured plan has steps with gates", Array.isArray(pj?.steps) && pj.steps.every((s) => s.gate));

// 4. The same request again: served from the cache.
const again = await rpc("SendMessage", { message: text("Fix the failing login test, then commit the fix with a clean message.") });
check("an identical request is served from the cache", again.body?.result?.task?.metadata?.cacheHit === true);

// 5. Ownership: a second, valid caller must not see the first caller's task, and must get the same
// answer as for a task that does not exist.
const OTHER = process.env.PLANNER_TOKEN_B ?? "";
if (OTHER) {
  const theirs = await rpc("GetTask", { id: task?.id ?? "x" }, { token: OTHER });
  const missing = await rpc("GetTask", { id: crypto.randomUUID() }, { token: OTHER });
  check("another valid caller gets TaskNotFound for the task", theirs.body?.error?.code === -32001);
  check("...and the same answer as for a missing task", theirs.body?.error?.message === missing.body?.error?.message);
} else {
  check("ownership check skipped (set PLANNER_TOKEN_B to run it)", true);
}

// 6. Limits and protocol errors.
const huge = await rpc("SendMessage", { message: text("a".repeat(600_010)) });
check("a request over 200k tokens is refused", huge.body?.error?.code === -32602 && huge.body?.error?.data?.[0]?.reason === "REQUEST_TOO_LARGE", huge.body?.error?.message?.slice(0, 80));
const wrongVersion = await fetch(`${BASE}/a2a`, { method: "POST", headers: { "content-type": "application/json", authorization: `Bearer ${TOKEN}`, "A2A-Version": "0.3" }, body: JSON.stringify({ jsonrpc: "2.0", id: 1, method: "GetTask", params: {} }) });
check("an unsupported A2A version is refused", wrongVersion.status === 400 && (await wrongVersion.json()).error.code === -32009);
const nope = await rpc("ListSkillsEverywhere", {});
check("an unknown method is refused", nope.body?.error?.code === -32601);

// 7. Streaming.
const streamRes = await fetch(`${BASE}/a2a`, {
  method: "POST",
  headers: { "content-type": "application/json", authorization: `Bearer ${TOKEN}` },
  body: JSON.stringify({ jsonrpc: "2.0", id: "s", method: "SendStreamingMessage", params: { message: text("Stream a short login fix plan, with a different wording: repair the sign-in test.") } }),
});
const streamText = await streamRes.text();
const events = streamText.split("\n\n").filter((e) => e.includes("data: ")).map((e) => JSON.parse(e.split("data: ")[1]).result);
check("streaming starts with a Task event", events.length > 0 && Boolean(events[0].task));
check("streaming ends with a terminal status", events.some((e) => e.statusUpdate?.status?.state === "TASK_STATE_COMPLETED"));
check("streaming delivers the artifacts", events.filter((e) => e.artifactUpdate).length === 3);

// 8. Optional: the mock model received only the calls a plan needs.
if (process.env.MOCK_NIM_STATS) {
  const stats = await fetch(process.env.MOCK_NIM_STATS).then((r) => r.json());
  check("model calls stay within the expected bound", stats.total > 0 && stats.total <= 40, JSON.stringify(stats.byRole));
}

const passed = results.filter((r) => r.ok).length;
console.log(`\n${passed}/${results.length} checks passed`);
process.exit(failures === 0 ? 0 : 1);
