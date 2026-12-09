// Service worker: the single policy point between a local agent and the browser.
//
// Motivation vs Logic: the agent is not trusted to restrict itself, and page text may try to steer
// it. So every request passes the same gate before any browser call: protocol check, per-site
// grant (judged on the tab's CURRENT url, so a redirect cannot escape it), challenge and
// sensitive-field checks, and a human confirmation for anything irreversible. Grants,
// confirmations, handoffs and the stop button are reachable only from popup.html, never from the bridge.
//
// Not yet exercised in a real Chrome by the automated tests: the CDP calls below follow the
// documented Chrome DevTools Protocol, and the pure logic in lib/ is what the tests cover.

import { checkAccess, confirmationReason, isSensitiveField, originOf, argsFingerprint, LEVELS } from "./lib/policy.js";
import { validateRequest, makeOk, makeError, ERROR, untrusted, withinSizeLimit, PROTOCOL_VERSION } from "./lib/protocol.js";
import { renderSnapshot, refStillMatches } from "./lib/snapshot.js";
import { detectChallenge } from "./lib/challenge.js";

const HOST = "com.advanced_browser.host";
const RANK = Object.fromEntries(LEVELS.map((l, i) => [l, i + 1]));
const CONFIRM_TTL_MS = 5 * 60 * 1000;
const MAX_EVENTS = 200;

let port = null;
let killed = false;
let sessionTabs = new Set();
let sessionGroupId = null;
const attached = new Set();
const snapshots = new Map(); // tabId -> { snapshotId, refs, challenge }
const buffers = new Map(); // tabId -> { console: [], network: [], seq: 0 }
const confirmations = new Map(); // confirmId -> { fp, tool, origin, summary, state, expires }
const handoffs = new Map(); // handoffId -> { tabId, reason, message, state }

// ---------- storage helpers ----------

async function getLocal(key, fallback) {
  const got = await chrome.storage.local.get(key);
  return got[key] ?? fallback;
}
async function getSession(key, fallback) {
  const got = await chrome.storage.session.get(key);
  return got[key] ?? fallback;
}
async function effectiveGrants() {
  const remembered = await getLocal("grants", {});
  const session = await getSession("sessionGrants", {});
  const merged = {};
  for (const [origin, level] of Object.entries(remembered)) merged[origin] = { level, remembered: true };
  for (const [origin, level] of Object.entries(session)) {
    if (!merged[origin] || RANK[level] > RANK[merged[origin].level]) merged[origin] = { level, remembered: false };
  }
  return merged;
}
async function audit(entry) {
  const log = await getLocal("audit", []);
  log.push({ t: new Date().toISOString(), ...entry });
  await chrome.storage.local.set({ audit: log.slice(-500) });
}

// ---------- native messaging connection ----------

function connect() {
  if (killed || port) return;
  try {
    port = chrome.runtime.connectNative(HOST);
  } catch {
    port = null;
    return;
  }
  port.onMessage.addListener((message) => { handleRequest(message).catch(() => {}); });
  port.onDisconnect.addListener(() => { port = null; void chrome.runtime.lastError; });
}

function reply(message) {
  if (!port) return;
  if (!withinSizeLimit(message)) {
    message = makeError(message.id, ERROR.INTERNAL, "result was larger than the native messaging limit; narrow the request");
  }
  port.postMessage(message);
}

chrome.runtime.onStartup.addListener(connect);
chrome.runtime.onInstalled.addListener(() => { chrome.alarms.create("ab-keepalive", { periodInMinutes: 0.5 }); connect(); });
chrome.alarms.onAlarm.addListener((alarm) => { if (alarm.name === "ab-keepalive") connect(); });
connect();

// ---------- debugger sessions ----------

async function ensureAttached(tabId) {
  if (attached.has(tabId)) return;
  try {
    await chrome.debugger.attach({ tabId }, "1.3");
  } catch (error) {
    if (!/already attached/i.test(String(error && error.message))) throw error;
  }
  attached.add(tabId);
  await Promise.all([
    cdp(tabId, "Page.enable"), cdp(tabId, "DOM.enable"), cdp(tabId, "Accessibility.enable"),
    cdp(tabId, "Runtime.enable"), cdp(tabId, "Network.enable"),
  ]);
}

function cdp(tabId, method, params = {}) {
  return chrome.debugger.sendCommand({ tabId }, method, params);
}

chrome.debugger.onDetach.addListener((source, reason) => {
  attached.delete(source.tabId);
  snapshots.delete(source.tabId);
  void audit({ tool: "debugger.detached", ok: false, code: reason });
});

chrome.debugger.onEvent.addListener((source, method, params) => {
  const buf = bufferFor(source.tabId);
  if (method === "Runtime.consoleAPICalled") {
    push(buf.console, buf, { level: params.type, text: redact(params.args.map((a) => a.value ?? a.description ?? "").join(" ")).slice(0, 500) });
  } else if (method === "Network.responseReceived") {
    push(buf.network, buf, { method: undefined, status: params.response.status, url: redactUrl(params.response.url), type: params.type });
  } else if (method === "Network.requestWillBeSent") {
    push(buf.network, buf, { method: params.request.method, url: redactUrl(params.request.url), type: params.type, phase: "request" });
  } else if (method === "Page.javascriptDialogOpening") {
    openHandoff(source.tabId, "other", "A page dialog is open. Dismiss it in the browser.");
  } else if (method === "Page.frameNavigated" && !params.frame.parentId) {
    snapshots.delete(source.tabId);
  }
});

chrome.tabs.onRemoved.addListener((tabId) => { attached.delete(tabId); snapshots.delete(tabId); buffers.delete(tabId); sessionTabs.delete(tabId); });

function bufferFor(tabId) {
  if (!buffers.has(tabId)) buffers.set(tabId, { console: [], network: [], seq: 0 });
  return buffers.get(tabId);
}
function push(list, buf, entry) {
  buf.seq += 1;
  list.push({ seq: buf.seq, ...entry });
  if (list.length > MAX_EVENTS) list.shift();
}
function redact(text) {
  return String(text)
    .replace(/eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}/g, "<jwt>")
    .replace(/\b(Bearer|Basic)\s+[A-Za-z0-9._~+/=-]{8,}/gi, "$1 <redacted>")
    .replace(/\b([A-Za-z0-9_]*(token|secret|password|passwd|apikey|api_key|auth)[A-Za-z0-9_]*)\s*[=:]\s*\S+/gi, "$1=<redacted>");
}
function redactUrl(url) {
  try {
    const parsed = new URL(url);
    for (const key of [...parsed.searchParams.keys()]) if (/token|key|secret|auth|pass|session|sig/i.test(key)) parsed.searchParams.set(key, "<redacted>");
    parsed.username = ""; parsed.password = "";
    return parsed.toString();
  } catch { return "<unparseable url>"; }
}

// ---------- request handling ----------

async function handleRequest(message) {
  const id = message && typeof message.id === "string" ? message.id : "unknown";
  if (message && message.event) return; // bridge events need no reply
  if (killed) return reply(makeError(id, ERROR.KILLED, "the person stopped the agent; it cannot act until they reconnect"));
  const valid = validateRequest(message);
  if (!valid.ok) return reply(makeError(id, valid.code, valid.message));
  const { tool } = message;
  const args = message.args || {};
  let origin;
  try {
    const target = await targetUrl(tool, args);
    origin = target ? originOf(target) : undefined;
    const access = checkAccess({ grants: Object.fromEntries(Object.entries(await effectiveGrants()).map(([o, g]) => [o, g.level])), origin, tool });
    if (!access.allowed) {
      await audit({ tool, origin, ok: false, code: access.code });
      return reply(makeError(id, access.code, access.message, { origin, required: access.required }));
    }
    const result = await dispatch(tool, args, origin);
    await audit({ tool, origin, ok: true });
    reply(makeOk(id, result));
  } catch (error) {
    const known = error && error.code && ERROR[error.code];
    await audit({ tool, origin, ok: false, code: known ? error.code : "INTERNAL" });
    reply(makeError(id, known ? error.code : ERROR.INTERNAL, known ? error.message : `browser call failed: ${String(error && error.message).slice(0, 200)}`, error && error.extra ? error.extra : {}));
  }
}

class Refusal extends Error {
  constructor(code, message, extra) { super(message); this.code = code; this.extra = extra; }
}

async function targetUrl(tool, args) {
  if (tool === "browser_tab_open") return args.url;
  if (tool === "browser_navigate" && args.url) return args.url;
  if (typeof args.tabId === "number") {
    const tab = await chrome.tabs.get(args.tabId);
    return tab.url;
  }
  return undefined;
}

// Ask the person first when an action looks irreversible. The agent repeats the call with the
// confirmId once the person has approved it in the popup; the approval is single use.
async function requireConfirmation(tool, args, origin, reason) {
  const fp = argsFingerprint(tool, args);
  if (args.confirmId) {
    const found = confirmations.get(args.confirmId);
    if (found && found.fp === fp && found.origin === origin && found.expires > Date.now()) {
      if (found.state === "approved") { confirmations.delete(args.confirmId); return; }
      if (found.state === "denied") { confirmations.delete(args.confirmId); throw new Refusal(ERROR.CONFIRMATION_DENIED, "the person denied this action"); }
      throw new Refusal(ERROR.CONFIRMATION_REQUIRED, "still waiting for the person to approve", { confirmId: args.confirmId, origin, action: tool });
    }
  }
  const confirmId = `c_${crypto.randomUUID().slice(0, 12)}`;
  confirmations.set(confirmId, { fp, tool, origin, summary: reason, state: "pending", expires: Date.now() + CONFIRM_TTL_MS });
  chrome.action.setBadgeText({ text: "!" });
  throw new Refusal(ERROR.CONFIRMATION_REQUIRED, `waiting for the person to approve: ${reason}`, { confirmId, origin, action: tool, summary: reason });
}

function openHandoff(tabId, reason, message) {
  for (const h of handoffs.values()) if (h.tabId === tabId && h.state === "waiting" && h.reason === reason) return h;
  const handoffId = `h_${crypto.randomUUID().slice(0, 12)}`;
  const entry = { handoffId, tabId, reason, message: String(message || "").slice(0, 300), state: "waiting" };
  handoffs.set(handoffId, entry);
  chrome.action.setBadgeText({ text: "!" });
  return entry;
}

function requireNoChallenge(tabId) {
  const known = snapshots.get(tabId);
  if (known && known.challenge && (known.challenge.kind === "captcha" || known.challenge.kind === "bot_check")) {
    const h = openHandoff(tabId, known.challenge.kind, known.challenge.hint);
    throw new Refusal(ERROR.HUMAN_REQUIRED, known.challenge.hint, { handoffId: h.handoffId, kind: known.challenge.kind });
  }
}

async function takeSnapshot(tabId, args = {}) {
  await ensureAttached(tabId);
  const tab = await chrome.tabs.get(tabId);
  const { nodes } = await cdp(tabId, "Accessibility.getFullAXTree");
  // Real input attributes for text-like fields, so a password field is recognised by its type.
  const domAttrs = {};
  let looked = 0;
  for (const node of nodes) {
    const role = node.role && node.role.value;
    if (node.backendDOMNodeId && (role === "textbox" || role === "searchbox" || role === "combobox") && looked < 80) {
      looked += 1;
      try {
        const described = await cdp(tabId, "DOM.describeNode", { backendNodeId: node.backendDOMNodeId });
        const attrs = described.node.attributes || [];
        const map = {};
        for (let i = 0; i + 1 < attrs.length; i += 2) map[attrs[i]] = attrs[i + 1];
        domAttrs[node.backendDOMNodeId] = { type: map.type, autocomplete: map.autocomplete };
      } catch { /* the node may have gone; leave it unclassified */ }
    }
  }
  let rootBackendId;
  if (typeof args.selector === "string" && args.selector) {
    const { root } = await cdp(tabId, "DOM.getDocument", { depth: 0 });
    let found;
    try { found = await cdp(tabId, "DOM.querySelector", { nodeId: root.nodeId, selector: args.selector }); }
    catch { throw new Refusal(ERROR.BAD_REQUEST, "the selector is not valid CSS"); }
    if (!found.nodeId) throw new Refusal(ERROR.BAD_REQUEST, "no element matches the selector");
    rootBackendId = (await cdp(tabId, "DOM.describeNode", { nodeId: found.nodeId })).node.backendNodeId;
  }
  const rendered = renderSnapshot(nodes, { maxNodes: args.maxNodes || 400, domAttrs, rootBackendId });
  if (rendered.scopeMissing) throw new Refusal(ERROR.BAD_REQUEST, "the selected element is not in the accessibility tree (it may be hidden)");
  const frameTree = await cdp(tabId, "Page.getFrameTree");
  const frameUrls = [];
  (function walk(t) { frameUrls.push(t.frame.url); (t.childFrames || []).forEach(walk); })(frameTree.frameTree);
  const challenge = detectChallenge({
    url: tab.url, title: tab.title, text: rendered.text, frameUrls,
    hasPasswordField: Object.values(rendered.refs).some((r) => r.sensitive && r.role === "textbox"),
  });
  const snapshotId = `s_${crypto.randomUUID().slice(0, 8)}`;
  snapshots.set(tabId, { snapshotId, refs: rendered.refs, challenge, text: rendered.text });
  return { tabId, snapshotId, url: tab.url, title: tab.title, truncated: rendered.truncated, challenge, ...untrusted(rendered.text) };
}

async function resolveRef(tabId, args) {
  const known = snapshots.get(tabId);
  if (!known || known.snapshotId !== args.snapshotId) throw new Refusal(ERROR.STALE_REF, "that snapshot is no longer current; call browser_snapshot again");
  const entry = known.refs[args.ref];
  if (!entry || !entry.backendNodeId) throw new Refusal(ERROR.STALE_REF, `unknown ref ${args.ref} in snapshot ${args.snapshotId}`);
  try {
    const partial = await cdp(tabId, "Accessibility.getPartialAXTree", { backendNodeId: entry.backendNodeId, fetchRelatives: false });
    const node = partial.nodes && partial.nodes[0];
    const now = { role: node && node.role && node.role.value, name: node && node.name && node.name.value };
    if (!refStillMatches(entry, now)) throw new Refusal(ERROR.STALE_REF, `element ${args.ref} changed since the snapshot; call browser_snapshot again`);
  } catch (error) {
    if (error instanceof Refusal) throw error;
    throw new Refusal(ERROR.STALE_REF, `element ${args.ref} no longer exists; call browser_snapshot again`);
  }
  return entry;
}

async function centre(tabId, backendNodeId) {
  await cdp(tabId, "DOM.scrollIntoViewIfNeeded", { backendNodeId });
  const { model } = await cdp(tabId, "DOM.getBoxModel", { backendNodeId });
  const [x1, y1, , , x3, y3] = model.content;
  return { x: (x1 + x3) / 2, y: (y1 + y3) / 2 };
}

async function callOn(tabId, backendNodeId, fn, args = []) {
  const { object } = await cdp(tabId, "DOM.resolveNode", { backendNodeId });
  const out = await cdp(tabId, "Runtime.callFunctionOn", { objectId: object.objectId, functionDeclaration: fn, arguments: args.map((value) => ({ value })), returnByValue: true });
  return out.result && out.result.value;
}

const KEYS = { Enter: 13, Tab: 9, Escape: 27, Backspace: 8, Delete: 46, ArrowUp: 38, ArrowDown: 40, ArrowLeft: 37, ArrowRight: 39, Home: 36, End: 35, PageUp: 33, PageDown: 34, " ": 32 };
async function pressKey(tabId, chord) {
  const parts = String(chord).split("+");
  const key = parts.pop();
  const mods = parts.reduce((m, p) => m | ({ Alt: 1, Control: 2, Meta: 4, Shift: 8 }[p] || 0), 0);
  const code = KEYS[key] || (key.length === 1 ? key.toUpperCase().charCodeAt(0) : 0);
  await cdp(tabId, "Input.dispatchKeyEvent", { type: "keyDown", key, modifiers: mods, windowsVirtualKeyCode: code, text: key.length === 1 && !mods ? key : undefined });
  await cdp(tabId, "Input.dispatchKeyEvent", { type: "keyUp", key, modifiers: mods, windowsVirtualKeyCode: code });
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function dispatch(tool, args, origin) {
  switch (tool) {
    case "browser_status": {
      const grants = await effectiveGrants();
      return {
        connected: Boolean(port), version: chrome.runtime.getManifest().version, protocol: PROTOCOL_VERSION,
        grants: Object.fromEntries(Object.entries(grants).map(([o, g]) => [o, g.level])),
        pendingConfirmations: [...confirmations.entries()].filter(([, c]) => c.state === "pending").map(([confirmId, c]) => ({ confirmId, origin: c.origin, summary: c.summary })),
        handoffs: [...handoffs.values()].map(({ handoffId, tabId, reason, state }) => ({ handoffId, tabId, reason, state })),
      };
    }
    case "browser_tabs_list": {
      const grants = await effectiveGrants();
      const tabs = await chrome.tabs.query({});
      return { tabs: tabs.filter((t) => t.url && grants[originOf(t.url)]).map((t) => ({ tabId: t.id, title: t.title, url: t.url, session: sessionTabs.has(t.id) })) };
    }
    case "browser_tab_open": {
      const tab = await chrome.tabs.create({ url: args.url, active: args.background === false });
      sessionTabs.add(tab.id);
      try {
        sessionGroupId = await chrome.tabs.group({ tabIds: [tab.id], groupId: sessionGroupId ?? undefined });
        await chrome.tabGroups.update(sessionGroupId, { title: "Agent session", color: "blue" });
      } catch { /* grouping is cosmetic */ }
      return { tabId: tab.id, url: tab.pendingUrl || tab.url };
    }
    case "browser_tab_close": {
      if (!sessionTabs.has(args.tabId)) throw new Refusal(ERROR.ORIGIN_NOT_ALLOWED, "only tabs this session opened can be closed");
      await chrome.tabs.remove(args.tabId);
      return { closed: true };
    }
    case "browser_navigate": {
      await ensureAttached(args.tabId);
      if (args.url) await cdp(args.tabId, "Page.navigate", { url: args.url });
      else if (args.action === "reload") await cdp(args.tabId, "Page.reload");
      else if (args.action === "back" || args.action === "forward") {
        const history = await cdp(args.tabId, "Page.getNavigationHistory");
        const entry = history.entries[history.currentIndex + (args.action === "back" ? -1 : 1)];
        if (!entry) throw new Refusal(ERROR.BAD_REQUEST, `no ${args.action} entry`);
        await cdp(args.tabId, "Page.navigateToHistoryEntry", { entryId: entry.id });
      } else throw new Refusal(ERROR.BAD_REQUEST, "give a url or an action");
      snapshots.delete(args.tabId);
      const tab = await chrome.tabs.get(args.tabId);
      return { url: tab.url, note: "take a new snapshot; if the site changed, it may need a grant" };
    }
    case "browser_snapshot": return takeSnapshot(args.tabId, args);
    case "browser_find": {
      const known = snapshots.get(args.tabId);
      if (!known) throw new Refusal(ERROR.STALE_REF, "take a snapshot first");
      let matcher;
      try { matcher = args.regex ? new RegExp(args.query, "i") : null; } catch { throw new Refusal(ERROR.BAD_REQUEST, "invalid regular expression"); }
      const needle = String(args.query).toLowerCase();
      const hits = known.text.split("\n").filter((line) => (matcher ? matcher.test(line) : line.toLowerCase().includes(needle))).slice(0, 50);
      return { snapshotId: known.snapshotId, ...untrusted(hits.join("\n")) };
    }
    case "browser_click": {
      await ensureAttached(args.tabId);
      requireNoChallenge(args.tabId);
      const entry = await resolveRef(args.tabId, args);
      const reason = confirmationReason({ tool, role: entry.role, name: entry.name });
      if (reason) await requireConfirmation(tool, args, origin, reason);
      const { x, y } = await centre(args.tabId, entry.backendNodeId);
      for (const clickCount of args.doubleClick ? [1, 2] : [1]) {
        await cdp(args.tabId, "Input.dispatchMouseEvent", { type: "mousePressed", x, y, button: "left", clickCount });
        await cdp(args.tabId, "Input.dispatchMouseEvent", { type: "mouseReleased", x, y, button: "left", clickCount });
      }
      await sleep(250);
      snapshots.delete(args.tabId);
      const tab = await chrome.tabs.get(args.tabId);
      return { clicked: true, url: tab.url, note: "take a new snapshot before the next action" };
    }
    case "browser_type": {
      await ensureAttached(args.tabId);
      requireNoChallenge(args.tabId);
      const entry = await resolveRef(args.tabId, args);
      if (entry.sensitive || isSensitiveField({ role: entry.role, name: entry.name })) {
        const h = openHandoff(args.tabId, "login", `The agent needs you to fill "${entry.name}" yourself.`);
        throw new Refusal(ERROR.HUMAN_REQUIRED, "this field holds a credential, card or one-time code; the person must fill it", { handoffId: h.handoffId });
      }
      const reason = confirmationReason({ tool, role: entry.role, name: entry.name, submit: args.submit });
      if (reason) await requireConfirmation(tool, args, origin, reason);
      await cdp(args.tabId, "DOM.focus", { backendNodeId: entry.backendNodeId });
      if (args.clear) await callOn(args.tabId, entry.backendNodeId, "function(){ if (this.select) this.select(); }");
      await cdp(args.tabId, "Input.insertText", { text: args.text });
      if (args.submit) await pressKey(args.tabId, "Enter");
      snapshots.delete(args.tabId);
      return { typed: args.text.length, note: "text is not echoed back; take a new snapshot to see the field" };
    }
    case "browser_select": {
      await ensureAttached(args.tabId);
      requireNoChallenge(args.tabId);
      const entry = await resolveRef(args.tabId, args);
      const chosen = await callOn(args.tabId, entry.backendNodeId, `function(values){
        const out = [];
        for (const o of this.options || []) { o.selected = values.includes(o.value) || values.includes(o.label) || values.includes(o.text); if (o.selected) out.push(o.value); }
        this.dispatchEvent(new Event('input', { bubbles: true })); this.dispatchEvent(new Event('change', { bubbles: true }));
        return out; }`, [args.values]);
      snapshots.delete(args.tabId);
      return { selected: chosen };
    }
    case "browser_press_key": {
      await ensureAttached(args.tabId);
      requireNoChallenge(args.tabId);
      await pressKey(args.tabId, args.key);
      return { pressed: args.key };
    }
    case "browser_upload_file": {
      await ensureAttached(args.tabId);
      const entry = await resolveRef(args.tabId, args);
      await requireConfirmation(tool, args, origin, `attach ${args.paths.length} file(s)`);
      await cdp(args.tabId, "DOM.setFileInputFiles", { files: args.paths, backendNodeId: entry.backendNodeId });
      return { attached: args.paths.length };
    }
    case "browser_download_wait": {
      const timeout = Math.min(args.timeoutMs || 15000, 60000);
      const found = await new Promise((resolve) => {
        const timer = setTimeout(() => { chrome.downloads.onChanged.removeListener(listener); resolve(null); }, timeout);
        const listener = async (delta) => {
          if (delta.state && delta.state.current === "complete") {
            clearTimeout(timer); chrome.downloads.onChanged.removeListener(listener);
            const [item] = await chrome.downloads.search({ id: delta.id });
            resolve(item);
          }
        };
        chrome.downloads.onChanged.addListener(listener);
      });
      if (!found) throw new Refusal(ERROR.TIMEOUT, "no download finished in time");
      return { filename: found.filename, bytes: found.fileSize, mime: found.mime };
    }
    case "browser_screenshot": {
      await ensureAttached(args.tabId);
      const shot = await cdp(args.tabId, "Page.captureScreenshot", { format: "png", captureBeyondViewport: Boolean(args.fullPage) });
      return { pngBase64: shot.data };
    }
    case "browser_wait_for": {
      await ensureAttached(args.tabId);
      const deadline = Date.now() + Math.min(args.timeoutMs || 10000, 60000);
      while (Date.now() < deadline) {
        const tab = await chrome.tabs.get(args.tabId);
        if (args.urlContains && tab.url.includes(args.urlContains)) return { matched: "url", url: tab.url };
        if (args.text) {
          const { nodes } = await cdp(args.tabId, "Accessibility.getFullAXTree");
          const hit = nodes.some((n) => !n.ignored && n.name && String(n.name.value).toLowerCase().includes(String(args.text).toLowerCase()));
          if (hit) return { matched: "text" };
        }
        await sleep(300);
      }
      throw new Refusal(ERROR.TIMEOUT, "the condition was not met in time");
    }
    case "browser_console": {
      await ensureAttached(args.tabId);
      const buf = bufferFor(args.tabId);
      return untrusted(JSON.stringify(buf.console.filter((e) => e.seq > (args.since || 0) && (!args.levels || args.levels.includes(e.level)))));
    }
    case "browser_network": {
      await ensureAttached(args.tabId);
      const buf = bufferFor(args.tabId);
      return { entries: buf.network.filter((e) => e.seq > (args.since || 0) && (!args.resourceTypes || args.resourceTypes.includes(e.type))) };
    }
    case "browser_frames": {
      await ensureAttached(args.tabId);
      const tree = await cdp(args.tabId, "Page.getFrameTree");
      const flat = [];
      (function walk(t) { flat.push({ frameId: t.frame.id, parentId: t.frame.parentId, origin: originOf(t.frame.url) || "other" }); (t.childFrames || []).forEach(walk); })(tree.frameTree);
      return { frames: flat };
    }
    case "browser_evaluate": {
      await ensureAttached(args.tabId);
      await requireConfirmation(tool, args, origin, "run script in the page");
      const out = await cdp(args.tabId, "Runtime.evaluate", { expression: args.expression, returnByValue: true, awaitPromise: true, timeout: 10000 });
      if (out.exceptionDetails) throw new Refusal(ERROR.INTERNAL, "the script threw an error");
      return untrusted(JSON.stringify((out.result && out.result.value) ?? null).slice(0, 20000));
    }
    case "browser_handoff": {
      const h = openHandoff(typeof args.tabId === "number" ? args.tabId : -1, args.reason, args.message);
      return { handoffId: h.handoffId, state: h.state, note: "wait for the person; check browser_status for the handoff to read resumed" };
    }
    default:
      throw new Refusal(ERROR.UNKNOWN_TOOL, `unknown tool ${tool}`);
  }
}

// ---------- the person's controls (popup only) ----------

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  const fromPopup = sender.id === chrome.runtime.id && sender.url === chrome.runtime.getURL("popup.html");
  if (!fromPopup) { sendResponse({ ok: false, message: "not allowed" }); return false; }
  popupMessage(message).then(sendResponse, (error) => sendResponse({ ok: false, message: String(error && error.message) }));
  return true; // async response
});

async function popupMessage(message) {
  switch (message.type) {
    case "popup.state": {
      const grants = await effectiveGrants();
      const log = await getLocal("audit", []);
      const now = Date.now();
      return {
        killed, connected: Boolean(port), grants,
        confirmations: [...confirmations.entries()].filter(([, c]) => c.state === "pending" && c.expires > now).map(([confirmId, c]) => ({ confirmId, origin: c.origin, summary: c.summary })),
        handoffs: [...handoffs.values()].filter((h) => h.state === "waiting"),
        audit: log.slice(-30).reverse(),
      };
    }
    case "popup.grant": {
      const origin = originOf(message.url);
      if (!origin || !(message.level in RANK)) return { ok: false, message: "this page cannot be granted" };
      const key = message.remember ? "grants" : "sessionGrants";
      const store = message.remember ? await getLocal("grants", {}) : await getSession("sessionGrants", {});
      store[origin] = message.level;
      await (message.remember ? chrome.storage.local : chrome.storage.session).set({ [key]: store });
      await audit({ tool: "popup.grant", origin, ok: true, code: message.level });
      return { ok: true };
    }
    case "popup.revoke": {
      for (const [area, key] of [[chrome.storage.local, "grants"], [chrome.storage.session, "sessionGrants"]]) {
        const got = await area.get(key);
        const store = got[key] || {};
        delete store[message.origin];
        await area.set({ [key]: store });
      }
      await audit({ tool: "popup.revoke", origin: message.origin, ok: true });
      return { ok: true };
    }
    case "popup.confirm": {
      const c = confirmations.get(message.confirmId);
      if (!c) return { ok: false, message: "that request has expired" };
      c.state = message.decision === "approve" ? "approved" : "denied";
      c.expires = Date.now() + CONFIRM_TTL_MS;
      chrome.action.setBadgeText({ text: "" });
      await audit({ tool: "popup.confirm", origin: c.origin, ok: true, code: c.state });
      return { ok: true };
    }
    case "popup.resume": {
      const h = handoffs.get(message.handoffId);
      if (h) h.state = "resumed";
      snapshots.delete(h ? h.tabId : -1);
      chrome.action.setBadgeText({ text: "" });
      return { ok: true };
    }
    case "popup.kill": {
      killed = true;
      for (const tabId of [...attached]) { try { await chrome.debugger.detach({ tabId }); } catch { /* already gone */ } }
      attached.clear(); snapshots.clear(); confirmations.clear(); handoffs.clear();
      await chrome.storage.session.set({ sessionGrants: {} });
      if (port) { port.disconnect(); port = null; }
      await audit({ tool: "popup.kill", ok: true });
      return { ok: true };
    }
    case "popup.reconnect": {
      killed = false;
      connect();
      return { ok: true };
    }
    default:
      return { ok: false, message: "unknown message" };
  }
}
