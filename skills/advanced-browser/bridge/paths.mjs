// Where the bridge keeps its socket, token and session files. Always a folder only the current
// user can open, so another local user cannot reach the browser.

import os from "node:os";
import path from "node:path";
import fs from "node:fs";
import crypto from "node:crypto";

export const HOST_NAME = "com.advanced_browser.host";

export function runtimeDir(env = process.env) {
  if (env.ADVANCED_BROWSER_HOME) return env.ADVANCED_BROWSER_HOME;
  return path.join(os.homedir(), ".advanced-browser");
}

export function ensureRuntimeDir(dir = runtimeDir()) {
  fs.mkdirSync(dir, { recursive: true, mode: 0o700 });
  if (process.platform !== "win32") fs.chmodSync(dir, 0o700);
  return dir;
}

export function socketPath(dir = runtimeDir()) {
  if (process.platform === "win32") return `\\\\.\\pipe\\advanced-browser-${crypto.createHash("sha1").update(dir).digest("hex").slice(0, 12)}`;
  // Unix socket paths are short (about 100 bytes); fall back to a hash in the temp dir if needed.
  const direct = path.join(dir, "bridge.sock");
  if (Buffer.byteLength(direct) < 100) return direct;
  return path.join(os.tmpdir(), `advanced-browser-${crypto.createHash("sha1").update(dir).digest("hex").slice(0, 12)}.sock`);
}

export function tokenPath(dir = runtimeDir()) {
  return path.join(dir, "token");
}

export function readOrCreateToken(dir = runtimeDir()) {
  ensureRuntimeDir(dir);
  const file = tokenPath(dir);
  if (fs.existsSync(file)) return fs.readFileSync(file, "utf8").trim();
  const token = crypto.randomBytes(32).toString("hex");
  fs.writeFileSync(file, `${token}\n`, { mode: 0o600 });
  return token;
}

export function auditPath(dir = runtimeDir()) {
  return path.join(dir, "audit.log");
}

export function sessionDir(dir = runtimeDir()) {
  const folder = path.join(dir, "session");
  fs.mkdirSync(folder, { recursive: true, mode: 0o700 });
  return folder;
}
