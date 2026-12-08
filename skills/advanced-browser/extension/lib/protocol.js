// Message protocol between the bridge and the extension. Pure functions.

import { TOOL_TIER, HUMAN_ONLY } from "./policy.js";

export const PROTOCOL_VERSION = 1;
// Chrome limits a native host's message to the browser at 1 MiB; stay under it.
export const MAX_MESSAGE_BYTES = 900 * 1024;
export const UNTRUSTED = "untrusted_page_content";

export const ERROR = Object.freeze({
  BAD_REQUEST: "BAD_REQUEST",
  UNKNOWN_TOOL: "UNKNOWN_TOOL",
  HUMAN_ONLY: "HUMAN_ONLY",
  ORIGIN_NOT_GRANTED: "ORIGIN_NOT_GRANTED",
  ORIGIN_NOT_ALLOWED: "ORIGIN_NOT_ALLOWED",
  GRANT_TOO_LOW: "GRANT_TOO_LOW",
  STALE_REF: "STALE_REF",
  CONFIRMATION_REQUIRED: "CONFIRMATION_REQUIRED",
  CONFIRMATION_DENIED: "CONFIRMATION_DENIED",
  HUMAN_REQUIRED: "HUMAN_REQUIRED",
  DEBUGGER_DETACHED: "DEBUGGER_DETACHED",
  TIMEOUT: "TIMEOUT",
  NOT_CONNECTED: "NOT_CONNECTED",
  KILLED: "KILLED",
  INTERNAL: "INTERNAL",
});

const ID_RE = /^[A-Za-z0-9_-]{1,64}$/;

function isPlainObject(value) {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

export function validateRequest(message) {
  if (!isPlainObject(message)) return { ok: false, code: ERROR.BAD_REQUEST, message: "request must be an object" };
  if (message.v !== PROTOCOL_VERSION) return { ok: false, code: ERROR.BAD_REQUEST, message: `unsupported protocol version ${String(message.v)}` };
  if (typeof message.id !== "string" || !ID_RE.test(message.id)) return { ok: false, code: ERROR.BAD_REQUEST, message: "id must be 1 to 64 letters, digits, - or _" };
  if (typeof message.tool !== "string") return { ok: false, code: ERROR.BAD_REQUEST, message: "tool must be a string" };
  if (HUMAN_ONLY.has(message.tool)) return { ok: false, code: ERROR.HUMAN_ONLY, message: `${message.tool} is for the person only` };
  if (!Object.prototype.hasOwnProperty.call(TOOL_TIER, message.tool)) return { ok: false, code: ERROR.UNKNOWN_TOOL, message: `unknown tool ${message.tool}` };
  if (message.args !== undefined && !isPlainObject(message.args)) return { ok: false, code: ERROR.BAD_REQUEST, message: "args must be an object" };
  return { ok: true };
}

export function makeOk(id, result) {
  return { v: PROTOCOL_VERSION, id, ok: true, result };
}

export function makeError(id, code, message, extra = {}) {
  return { v: PROTOCOL_VERSION, id, ok: false, error: { code, message, ...extra } };
}

// Page text is data. It is always labelled, so a client can show it differently from instructions.
export function untrusted(content) {
  return { trust: UNTRUSTED, content: String(content) };
}

export function withinSizeLimit(message) {
  return Buffer_byteLength(JSON.stringify(message)) <= MAX_MESSAGE_BYTES;
}

function Buffer_byteLength(text) {
  if (typeof Buffer !== "undefined") return Buffer.byteLength(text, "utf8");
  return new TextEncoder().encode(text).length;
}
