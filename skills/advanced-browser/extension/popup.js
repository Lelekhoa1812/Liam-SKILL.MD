// Popup: the only place a person grants sites, approves actions, resumes after a handoff or stops
// the agent. These actions are never reachable through the bridge.

const $ = (id) => document.getElementById(id);
const send = (message) => chrome.runtime.sendMessage(message);

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text; // textContent only: page-derived strings are never parsed as HTML
  if (className) node.className = className;
  return node;
}

async function render() {
  const state = await send({ type: "popup.state" });
  $("status").textContent = state.killed ? "Stopped. The agent cannot act until you reconnect." : state.connected ? "Connected to the agent." : "Not connected to an agent.";

  const needs = $("needs");
  needs.replaceChildren();
  for (const c of state.confirmations) {
    const row = el("div", undefined, "row");
    row.append(el("span", `${c.origin}: ${c.summary}`));
    const yes = el("button", "Approve", "primary");
    yes.onclick = async () => { await send({ type: "popup.confirm", confirmId: c.confirmId, decision: "approve" }); render(); };
    const no = el("button", "Deny");
    no.onclick = async () => { await send({ type: "popup.confirm", confirmId: c.confirmId, decision: "deny" }); render(); };
    row.append(yes, no);
    needs.append(row);
  }
  for (const h of state.handoffs) {
    const row = el("div", undefined, "row");
    row.append(el("span", `${h.reason}: ${h.message || "the agent is waiting for you"}`));
    const done = el("button", "Done, resume", "primary");
    done.onclick = async () => { await send({ type: "popup.resume", handoffId: h.handoffId }); render(); };
    row.append(done);
    needs.append(row);
  }
  if (!needs.children.length) needs.append(el("div", "Nothing is waiting for you.", "empty"));

  const grants = $("grants");
  grants.replaceChildren();
  const all = Object.entries(state.grants);
  for (const [origin, info] of all) {
    const row = el("div", undefined, "row");
    row.append(el("span", `${origin} (${info.level}${info.remembered ? ", remembered" : ", this session"})`));
    const revoke = el("button", "Revoke");
    revoke.onclick = async () => { await send({ type: "popup.revoke", origin }); render(); };
    row.append(revoke);
    grants.append(row);
  }
  if (!all.length) grants.append(el("div", "No sites granted.", "empty"));

  $("audit").textContent = state.audit.map((a) => `${a.t.slice(11, 19)} ${a.ok ? "ok " : "err"} ${a.tool} ${a.origin || ""} ${a.code || ""}`).join("\n") || "No activity yet.";
}

$("grant").onclick = async () => {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (!tab || !tab.url) return;
  const reply = await send({ type: "popup.grant", url: tab.url, level: $("level").value, remember: $("remember").checked });
  if (!reply.ok) $("status").textContent = reply.message;
  render();
};
$("kill").onclick = async () => { await send({ type: "popup.kill" }); render(); };
$("reconnect").onclick = async () => { await send({ type: "popup.reconnect" }); render(); };

render();
setInterval(render, 2000);
