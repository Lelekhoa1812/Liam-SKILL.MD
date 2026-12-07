// Checks the walkthrough's planner chat proxy against a running site (npm start) and its planner.
// Usage: SITE_URL=http://127.0.0.1:3300 node scripts/check-planner-proxy.mjs
// It sends one real chat turn to the planner, so it uses one NIM call. It never starts a plan.
const SITE = (process.env.SITE_URL ?? "").replace(/\/$/, "");
if (!SITE) {
  console.error("set SITE_URL, for example SITE_URL=http://127.0.0.1:3300");
  process.exit(2);
}

let failures = 0;
function check(name, ok, detail = "") {
  if (!ok) failures += 1;
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail ? `  (${detail})` : ""}`);
}

function cookieFrom(res) {
  const lines = res.headers.getSetCookie?.() ?? [];
  return lines.find((line) => line.startsWith("planner_visitor=")) ?? null;
}

// 1. The chat launcher is on the page.
{
  const html = await (await fetch(`${SITE}/`)).text();
  check("the page offers the planner launcher", html.includes("Ask the planner"));
}

// 2. Malformed chat input is refused by the planner and relayed unchanged.
{
  const res = await fetch(`${SITE}/api/planner/chat`, {
    method: "POST",
    headers: { "content-type": "application/json", "x-forwarded-for": "198.51.100.200" },
    body: JSON.stringify({ messages: [] }),
  });
  const body = await res.json().catch(() => ({}));
  check("an empty chat is refused with 400", res.status === 400 && typeof body.error === "string", `HTTP ${res.status}`);
}

// 3. An oversized body is refused by the proxy before it reaches the planner.
{
  const res = await fetch(`${SITE}/api/planner/chat`, {
    method: "POST",
    headers: { "content-type": "application/json", "x-forwarded-for": "198.51.100.201" },
    body: JSON.stringify({ messages: [{ role: "user", text: "x".repeat(70_000) }] }),
  });
  check("an oversized chat body is refused with 413", res.status === 413, `HTTP ${res.status}`);
}

// 4. One real chat turn streams a reply and the planner's visitor cookie reaches the browser.
let cookie = null;
{
  const res = await fetch(`${SITE}/api/planner/chat`, {
    method: "POST",
    headers: { "content-type": "application/json", "x-forwarded-for": "198.51.100.202" },
    body: JSON.stringify({ messages: [{ role: "user", text: "I want a plan to move our billing export to streaming." }] }),
  });
  const reply = await res.text();
  const setCookie = cookieFrom(res);
  check("a chat turn streams a reply through the proxy", res.status === 200 && reply.trim().length > 0, `HTTP ${res.status}, ${reply.length} characters`);
  check("the visitor cookie is passed to the browser, HttpOnly", Boolean(setCookie) && /HttpOnly/i.test(setCookie));
  cookie = setCookie ? setCookie.split(";")[0] : null;
}

// 5. A plan request is accepted only with a task, and a bad task id is refused.
{
  const res = await fetch(`${SITE}/api/planner/plan`, {
    method: "POST",
    headers: { "content-type": "application/json", "x-forwarded-for": "198.51.100.203", ...(cookie ? { cookie } : {}) },
    body: JSON.stringify({ task: "   " }),
  });
  check("an empty plan request is refused with 400", res.status === 400, `HTTP ${res.status}`);
  const bad = await fetch(`${SITE}/api/planner/plan?id=${encodeURIComponent("../../etc")}`, {
    headers: { "x-forwarded-for": "198.51.100.203", ...(cookie ? { cookie } : {}) },
  });
  check("a malformed plan id is refused with 404", bad.status === 404, `HTTP ${bad.status}`);
}

console.log(`\n${failures === 0 ? "All proxy checks passed." : `${failures} proxy check(s) failed.`}`);
process.exit(failures === 0 ? 0 : 1);
