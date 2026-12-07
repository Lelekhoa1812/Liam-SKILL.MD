// End-to-end check of the planner chat over HTTP: the landing section, the chat turn, the visitor cookie,
// the plan hand-off and polling, ownership and the plan allowance. Run against a server with the mock NIM.
// Usage: CHAT_URL=http://127.0.0.1:3200 node scripts/chat-e2e.mjs
const BASE = (process.env.CHAT_URL ?? "").replace(/\/$/, "");
if (!BASE) {
  console.error("set CHAT_URL, for example CHAT_URL=http://127.0.0.1:3200");
  process.exit(2);
}

// A unique client address per run keeps the plan allowance (5 a day) from carrying over between runs.
const RUN_IP = `198.51.100.${1 + Math.floor(Math.random() * 250)}.${Math.floor(Math.random() * 250)}`;
const PLAN_ALLOWANCE = 5;

let failures = 0;
function check(name, ok, detail = "") {
  if (!ok) failures += 1;
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail ? `  (${detail})` : ""}`);
}

function visitorCookie(res) {
  const raw = res.headers.getSetCookie?.() ?? [res.headers.get("set-cookie") ?? ""];
  return raw.find((line) => line.startsWith("planner_visitor=")) ?? null;
}

function cookieValue(setCookie) {
  return setCookie ? setCookie.split(";")[0] : "";
}

async function chat(messages, { cookie = "", ip = RUN_IP } = {}) {
  return fetch(`${BASE}/api/chat`, {
    method: "POST",
    headers: { "content-type": "application/json", "x-forwarded-for": ip, ...(cookie ? { cookie } : {}) },
    body: JSON.stringify({ messages }),
  });
}

async function plan(task, { cookie = "", ip = RUN_IP } = {}) {
  return fetch(`${BASE}/api/chat/plan`, {
    method: "POST",
    headers: { "content-type": "application/json", "x-forwarded-for": ip, ...(cookie ? { cookie } : {}) },
    body: JSON.stringify({ task }),
  });
}

async function readPlan(id, { cookie = "", ip = RUN_IP } = {}) {
  return fetch(`${BASE}/api/chat/plan?id=${encodeURIComponent(id)}`, {
    headers: { "x-forwarded-for": ip, ...(cookie ? { cookie } : {}) },
  });
}

async function waitForPlan(id, cookie) {
  for (let i = 0; i < 180; i += 1) {
    const res = await readPlan(id, { cookie });
    const view = await res.json();
    if (view.state === "TASK_STATE_COMPLETED" || view.state === "TASK_STATE_FAILED") return view;
    await new Promise((resolve) => setTimeout(resolve, 1000));
  }
  return null;
}

// 1. The landing page carries the chat section below the agent card.
{
  const res = await fetch(`${BASE}/`);
  const html = await res.text();
  check("landing page serves the chat section", res.status === 200 && html.includes("Ask the planner") && html.includes('id="chat"'), `HTTP ${res.status}`);
}

// 2. Malformed chat input is refused before any model call.
{
  const empty = await chat([]);
  const body = await empty.json().catch(() => ({}));
  check("empty chat is refused with 400", empty.status === 400 && typeof body.error === "string", `HTTP ${empty.status}`);

  const lastFromAssistant = await chat([{ role: "assistant", text: "Hello." }]);
  check("a last message from the assistant is refused with 400", lastFromAssistant.status === 400, `HTTP ${lastFromAssistant.status}`);

  const notJson = await fetch(`${BASE}/api/chat`, { method: "POST", headers: { "content-type": "application/json", "x-forwarded-for": RUN_IP }, body: "{not json" });
  check("non-JSON chat body is refused with 400", notJson.status === 400, `HTTP ${notJson.status}`);
}

// 3. A normal turn streams a reply and gives the visitor an HttpOnly cookie.
let cookie = "";
{
  const res = await chat([{ role: "user", text: "I need a plan to move our billing export to streaming." }]);
  const reply = await res.text();
  const setCookie = visitorCookie(res);
  cookie = cookieValue(setCookie);
  check("a chat turn streams a reply", res.status === 200 && reply.trim().length > 0, `HTTP ${res.status}, ${reply.length} characters`);
  check("the chat reply asks a question before it declares ready", !reply.includes("[[READY]]"));
  check("the visitor cookie is HttpOnly and scoped to the site", Boolean(setCookie) && /HttpOnly/i.test(setCookie) && /Path=\//.test(setCookie) && /SameSite=Lax/i.test(setCookie));
}

// 4. Once the visitor confirms the goal, the reply carries the ready marker and the request text.
let readyTask = "";
{
  const res = await chat(
    [
      { role: "user", text: "I need a plan to move our billing export to streaming." },
      { role: "assistant", text: "What does done look like?" },
      { role: "user", text: "Ready. Done means 50k rows export within the memory limit, with a test." },
    ],
    { cookie },
  );
  const reply = await res.text();
  const marker = reply.indexOf("[[READY]]");
  check("a confirmed request is marked ready", res.status === 200 && marker !== -1, `HTTP ${res.status}`);
  readyTask = marker === -1 ? "" : reply.slice(marker + "[[READY]]".length).trim();
  check("the ready reply includes the request text", readyTask.length > 0);
}

// 5. The ready request is sent to the planner; the browser polls until a plan is ready.
let taskId = "";
let completed = null;
if (readyTask) {
  const res = await plan(readyTask, { cookie });
  const view = await res.json().catch(() => ({}));
  taskId = view.taskId ?? "";
  check("a plan is accepted with 202 and a task id", res.status === 202 && /^[A-Za-z0-9-]{8,64}$/.test(taskId), `HTTP ${res.status}`);

  if (taskId) {
    completed = await waitForPlan(taskId, cookie);
    const done = completed?.state === "TASK_STATE_COMPLETED";
    check("the plan completes", done, completed?.state ?? "timed out");
    check("the completed view carries the plan markdown", done && typeof completed.plan === "string" && completed.plan.length > 0);
    check("the completed view carries a confidence level", done && typeof completed.confidence === "string");
  }
}

// 6. Another visitor cannot read the task, and bad ids are refused.
if (taskId) {
  const stranger = await readPlan(taskId, { ip: `203.0.113.${1 + Math.floor(Math.random() * 250)}` });
  check("another visitor gets 404 for the task", stranger.status === 404, `HTTP ${stranger.status}`);
  const bad = await readPlan("../../etc/passwd", { cookie });
  check("a malformed task id is refused with 404", bad.status === 404, `HTTP ${bad.status}`);
}

// 7. The plan allowance is enforced per address: the first plans are accepted, the next is refused.
{
  // The plan in step 5 already counts once; send only the attempts that remain, then one more to be refused.
  let accepted = taskId ? 1 : 0;
  const attempts = PLAN_ALLOWANCE + 1 - accepted;
  let refusedAt = null;
  for (let i = 0; i < attempts; i += 1) {
    const res = await plan(`Plan allowance check ${i} for the billing export, with a test and a rollback step.`, { cookie });
    if (res.status === 202) accepted += 1;
    else {
      refusedAt = res.status;
      check("the plan after the allowance is refused with 429 and a retry-after", res.status === 429 && Number(res.headers.get("retry-after")) > 0, `HTTP ${res.status}`);
      break;
    }
  }
  check(`exactly ${PLAN_ALLOWANCE} plans are accepted per address per day`, accepted === PLAN_ALLOWANCE && refusedAt === 429, `accepted ${accepted}, then HTTP ${refusedAt}`);
}

console.log(`\n${failures === 0 ? "All chat checks passed." : `${failures} chat check(s) failed.`}`);
process.exit(failures === 0 ? 0 : 1);
