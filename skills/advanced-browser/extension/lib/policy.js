// Access policy for the advanced-browser extension. Pure functions, no browser APIs, so the
// bridge and the tests can import the exact code the extension runs.
//
// Motivation vs Logic: every decision about what an agent may do is made here, in one place the
// human can read. The agent is never trusted to police itself, so tool tiers, per-site grants,
// confirmation rules and sensitive-field handling are enforced in code before any browser call.

export const LEVELS = ["read", "interact", "upload", "evaluate"];
const RANK = Object.fromEntries(LEVELS.map((name, i) => [name, i + 1]));

// null means the tool needs no site grant (it touches no page).
export const TOOL_TIER = {
  browser_status: null,
  browser_tabs_list: "read",
  browser_tab_open: "interact",
  browser_tab_close: "interact",
  browser_navigate: "interact",
  browser_snapshot: "read",
  browser_find: "read",
  browser_click: "interact",
  browser_type: "interact",
  browser_select: "interact",
  browser_press_key: "interact",
  browser_upload_file: "upload",
  browser_download_wait: "interact",
  browser_screenshot: "read",
  browser_wait_for: "read",
  browser_console: "read",
  browser_network: "read",
  browser_frames: "read",
  browser_evaluate: "evaluate",
  browser_handoff: null,
};

// Tools only the human may trigger, through the extension's own pages. They are never callable
// over the bridge, so an injected instruction cannot approve its own action.
export const HUMAN_ONLY = new Set(["browser_confirm", "browser_grant", "browser_revoke"]);

export function originOf(url) {
  try {
    const parsed = new URL(url);
    if (parsed.protocol !== "https:" && parsed.protocol !== "http:") return null;
    if (parsed.username || parsed.password) return null;
    return parsed.origin;
  } catch {
    return null;
  }
}

export function checkAccess({ grants, origin, tool }) {
  if (HUMAN_ONLY.has(tool)) return { allowed: false, code: "HUMAN_ONLY", message: `${tool} can only be used by the person, in the extension` };
  if (!(tool in TOOL_TIER)) return { allowed: false, code: "UNKNOWN_TOOL", message: `unknown tool ${tool}` };
  const needed = TOOL_TIER[tool];
  if (needed === null) return { allowed: true, required: null };
  if (!origin) return { allowed: false, code: "ORIGIN_NOT_ALLOWED", message: "only http and https pages without embedded credentials can be controlled" };
  const have = grants && grants[origin];
  if (!have || !(have in RANK)) {
    return { allowed: false, code: "ORIGIN_NOT_GRANTED", required: needed, message: `no grant for ${origin}; the person must grant it in the extension` };
  }
  if (RANK[have] < RANK[needed]) {
    return { allowed: false, code: "GRANT_TOO_LOW", required: needed, have, message: `${origin} is granted at ${have}; ${tool} needs ${needed}` };
  }
  return { allowed: true, required: needed };
}

const IRREVERSIBLE = /\b(pay|place\s+order|buy|purchase|checkout|submit|send|delete|remove|erase|confirm|publish|post|transfer|withdraw|subscribe|unsubscribe|sign\s*out|log\s*out|close\s+account|deactivate|authori[sz]e|grant\s+access|donate)\b/i;

// Decide whether an action needs the human's approval first. Conservative on purpose: a false
// alarm costs one click, a missed one can cost money or send a message nobody approved.
export function confirmationReason({ tool, role, name, submit }) {
  if (tool === "browser_evaluate") return "run script in the page";
  if (tool === "browser_upload_file") return "upload a file to the site";
  if (tool === "browser_type" && submit) return "type and submit";
  if (tool === "browser_click" && (role === "button" || role === "link" || role === "menuitem")) {
    if (IRREVERSIBLE.test(name || "")) return `click "${String(name).slice(0, 80)}"`;
  }
  if (tool === "browser_press_key" && role === "textbox") return null;
  return null;
}

const SENSITIVE_NAME = /(pass(word|code)?|pwd|card\s*(number|no)|cc-?num|cvv|cvc|security\s*code|one[- ]time|otp|2fa|verification\s*code|ssn|social\s*security|iban|routing\s*number|account\s*number|secret|api[\s_-]?key|token)/i;
const SENSITIVE_AUTOCOMPLETE = /(current-password|new-password|one-time-code|cc-number|cc-csc|cc-exp)/i;

export function isSensitiveField({ role, type, name, autocomplete }) {
  if (type === "password") return true;
  if (autocomplete && SENSITIVE_AUTOCOMPLETE.test(autocomplete)) return true;
  if ((role === "textbox" || role === "searchbox" || role === "combobox" || !role) && SENSITIVE_NAME.test(name || "")) return true;
  return false;
}

const DENIED_UPLOAD = [
  /(^|\/)\.env(\.|$)/i, /(^|\/)\.ssh(\/|$)/i, /(^|\/)\.aws(\/|$)/i, /(^|\/)\.gnupg(\/|$)/i,
  /(^|\/)\.kube(\/|$)/i, /(^|\/)id_(rsa|dsa|ecdsa|ed25519)/i, /\.(pem|key|p12|pfx|kdbx)$/i,
  /(^|\/)(credentials|secrets?)(\.|$)/i, /(^|\/)\.netrc$/i, /(^|\/)\.npmrc$/i,
];

function resolveSegments(path) {
  const out = [];
  for (const part of path.replace(/\\/g, "/").split("/")) {
    if (part === "" || part === ".") continue;
    if (part === "..") { if (!out.length) return null; out.pop(); continue; }
    out.push(part);
  }
  return out;
}

// Pure string check. The bridge adds a realpath check, so symlinks cannot escape the folder.
export function uploadPathAllowed(path, approvedDir) {
  if (typeof path !== "string" || typeof approvedDir !== "string" || !approvedDir) return { allowed: false, reason: "no approved upload folder is set" };
  const file = resolveSegments(path);
  const dir = resolveSegments(approvedDir);
  if (!file || !dir || dir.length === 0) return { allowed: false, reason: "path escapes its folder" };
  const inside = dir.every((part, i) => file[i] === part) && file.length > dir.length;
  if (!inside) return { allowed: false, reason: "file is outside the approved upload folder" };
  const normal = "/" + file.join("/");
  if (DENIED_UPLOAD.some((rule) => rule.test(normal))) return { allowed: false, reason: "file name looks like a credential or key" };
  return { allowed: true };
}

// A stable fingerprint of a call so an approval cannot be reused for a different action.
export function argsFingerprint(tool, args) {
  const clean = { ...args };
  delete clean.confirmId;
  const stable = JSON.stringify(clean, Object.keys(clean).sort());
  let hash = 5381;
  const text = `${tool}|${stable}`;
  for (let i = 0; i < text.length; i += 1) hash = ((hash << 5) + hash + text.charCodeAt(i)) >>> 0;
  return hash.toString(16);
}
