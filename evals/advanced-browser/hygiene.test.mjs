import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.join(path.dirname(fileURLToPath(import.meta.url)), "..", "..", "skills", "advanced-browser");
const read = (p) => fs.readFileSync(path.join(root, p), "utf8");
const manifest = JSON.parse(read("extension/manifest.json"));

test("the extension asks for the narrowest permissions that work", () => {
  assert.deepEqual([...manifest.permissions].sort(), ["alarms", "debugger", "downloads", "nativeMessaging", "storage", "tabGroups", "tabs"]);
  for (const banned of ["cookies", "webRequest", "webRequestBlocking", "scripting", "history", "clipboardRead", "management", "proxy", "browsingData", "declarativeNetRequest"]) {
    assert.ok(!manifest.permissions.includes(banned), banned);
  }
  assert.equal(manifest.host_permissions, undefined);
  assert.equal(manifest.optional_host_permissions, undefined);
  assert.equal(manifest.content_scripts, undefined);
  assert.equal(manifest.manifest_version, 3);
  assert.match(manifest.content_security_policy.extension_pages, /script-src 'self'/);
  assert.ok(!/unsafe-eval|unsafe-inline|https?:/.test(manifest.content_security_policy.extension_pages));
});

test("extension code makes no network calls, runs no remote or dynamic code and reads no cookies", () => {
  for (const file of ["service-worker.js", "popup.js", "lib/policy.js", "lib/protocol.js", "lib/snapshot.js", "lib/challenge.js"]) {
    const code = read(`extension/${file}`);
    assert.ok(!/\bfetch\s*\(/.test(code), `${file} must not fetch`);
    assert.ok(!/XMLHttpRequest|WebSocket|importScripts/.test(code), `${file} network or remote import`);
    assert.ok(!/\beval\s*\(|new Function\s*\(/.test(code), `${file} dynamic code`);
    assert.ok(!/chrome\.cookies|Network\.getCookies|Network\.getAllCookies|document\.cookie/.test(code), `${file} cookies`);
    assert.ok(!/innerHTML|outerHTML|insertAdjacentHTML|document\.write/.test(code), `${file} html injection`);
  }
});

test("the popup is the only caller of the human-only controls", () => {
  const worker = read("extension/service-worker.js");
  assert.match(worker, /sender\.id === chrome\.runtime\.id && sender\.url === chrome\.runtime\.getURL\("popup\.html"\)/);
  const bridge = read("bridge/server.mjs") + read("bridge/tools.mjs");
  for (const human of ["popup.grant", "popup.confirm", "popup.kill", "browser_confirm", "browser_grant"]) assert.ok(!bridge.includes(human), `${human} must not be reachable from the bridge`);
});

test("the bridge never opens a TCP listener", () => {
  for (const file of ["bridge/server.mjs", "bridge/host.mjs", "bridge/paths.mjs"]) {
    const code = read(file);
    assert.ok(!/listen\(\s*\d|createServer\([^)]*\)\.listen\(\s*\d|0\.0\.0\.0|127\.0\.0\.1/.test(code), file);
  }
});

test("no solver, evasion or robots-bypass code ships with the skill", () => {
  const all = ["bridge/server.mjs", "bridge/tools.mjs", "bridge/robots.mjs", "extension/service-worker.js", "extension/lib/challenge.js", "SKILL.md"].map(read).join("\n").toLowerCase();
  for (const word of ["solve_captcha", "solvecaptcha", "2captcha", "anticaptcha", "stealth", "navigator.webdriver", "ignore robots", "bypass robots"]) {
    assert.ok(!all.includes(word), word);
  }
});

// Every script the browser or Node loads must parse. The unit tests import the libraries but not
// the service worker or popup, so a syntax error there would only show up in a real browser.
test("every extension and bridge script parses", async () => {
  const { execFileSync } = await import("node:child_process");
  const fsm = await import("node:fs");
  const pathm = await import("node:path");
  const { fileURLToPath } = await import("node:url");
  const root = pathm.resolve(pathm.dirname(fileURLToPath(import.meta.url)), "..", "..", "skills", "advanced-browser");
  const files = [];
  for (const dir of ["extension", "extension/lib", "bridge"]) {
    for (const name of fsm.readdirSync(pathm.join(root, dir))) {
      if (/\.m?js$/.test(name)) files.push(pathm.join(root, dir, name));
    }
  }
  assert.ok(files.length >= 10, `expected the extension and bridge scripts, found ${files.length}`);
  for (const file of files) {
    try {
      execFileSync(process.execPath, ["--check", file], { stdio: "pipe" });
    } catch (error) {
      assert.fail(`${pathm.relative(root, file)} does not parse:\n${error.stderr}`);
    }
  }
});
