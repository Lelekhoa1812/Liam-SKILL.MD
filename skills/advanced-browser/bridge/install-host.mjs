#!/usr/bin/env node
// Registers the native messaging host so Chrome lets the extension start it. Writes one small
// manifest and one wrapper script, both under the current user's folders. Dry run by default.
//
//   node install-host.mjs --extension-id <32 letters a-p> [--browser chrome] [--write]
//   node install-host.mjs --uninstall --browser chrome --write

import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { HOST_NAME, runtimeDir, ensureRuntimeDir } from "./paths.mjs";

const HERE = path.dirname(fileURLToPath(import.meta.url));

export function manifestDir(browser, platform = process.platform, home = os.homedir()) {
  const mac = path.join(home, "Library", "Application Support");
  const table = {
    darwin: {
      chrome: path.join(mac, "Google", "Chrome", "NativeMessagingHosts"),
      chromium: path.join(mac, "Chromium", "NativeMessagingHosts"),
      edge: path.join(mac, "Microsoft Edge", "NativeMessagingHosts"),
      brave: path.join(mac, "BraveSoftware", "Brave-Browser", "NativeMessagingHosts"),
    },
    linux: {
      chrome: path.join(home, ".config", "google-chrome", "NativeMessagingHosts"),
      chromium: path.join(home, ".config", "chromium", "NativeMessagingHosts"),
      edge: path.join(home, ".config", "microsoft-edge", "NativeMessagingHosts"),
      brave: path.join(home, ".config", "BraveSoftware", "Brave-Browser", "NativeMessagingHosts"),
    },
  };
  return table[platform]?.[browser] ?? null;
}

export function buildManifest({ extensionId, wrapperPath }) {
  if (!/^[a-p]{32}$/.test(extensionId || "")) throw new Error("--extension-id must be the 32-letter id shown on chrome://extensions");
  return {
    name: HOST_NAME,
    description: "advanced-browser native messaging host",
    path: wrapperPath,
    type: "stdio",
    allowed_origins: [`chrome-extension://${extensionId}/`],
  };
}

function parse(argv) {
  const out = { browser: "chrome", write: false, uninstall: false };
  for (let i = 0; i < argv.length; i += 1) {
    const a = argv[i];
    if (a === "--extension-id") out.extensionId = argv[++i];
    else if (a === "--browser") out.browser = argv[++i];
    else if (a === "--write") out.write = true;
    else if (a === "--uninstall") out.uninstall = true;
    else if (a === "--help" || a === "-h") out.help = true;
    else throw new Error(`unknown argument ${a}`);
  }
  return out;
}

function main() {
  const opts = parse(process.argv.slice(2));
  if (opts.help) {
    console.log("usage: install-host.mjs --extension-id <id> [--browser chrome|chromium|edge|brave] [--write] | --uninstall [--browser b] [--write]\nDry run unless --write. macOS and Linux only; on Windows register the manifest in the registry by hand.");
    return;
  }
  const dir = manifestDir(opts.browser);
  if (!dir) throw new Error(`unsupported platform or browser: ${process.platform} / ${opts.browser}`);
  const manifestFile = path.join(dir, `${HOST_NAME}.json`);
  if (opts.uninstall) {
    console.log(`${opts.write ? "removing" : "would remove"} ${manifestFile}`);
    if (opts.write) fs.rmSync(manifestFile, { force: true });
    return;
  }
  const home = ensureRuntimeDirIfWriting(opts.write);
  const wrapperPath = path.join(home, "run-host.sh");
  const manifest = buildManifest({ extensionId: opts.extensionId, wrapperPath });
  const wrapper = `#!/bin/sh\nexec "${process.execPath}" "${path.join(HERE, "host.mjs")}"\n`;
  console.log(`${opts.write ? "writing" : "would write"} ${manifestFile}\n${JSON.stringify(manifest, null, 2)}`);
  console.log(`${opts.write ? "writing" : "would write"} ${wrapperPath}`);
  if (opts.write) {
    fs.mkdirSync(dir, { recursive: true });
    fs.writeFileSync(manifestFile, `${JSON.stringify(manifest, null, 2)}\n`);
    fs.writeFileSync(wrapperPath, wrapper, { mode: 0o755 });
  } else {
    console.log("dry run: pass --write to apply");
  }
}

function ensureRuntimeDirIfWriting(write) {
  return write ? ensureRuntimeDir() : runtimeDir();
}

if (process.argv[1] && fileURLToPath(import.meta.url) === path.resolve(process.argv[1])) {
  try { main(); } catch (error) { console.error(error.message); process.exit(1); }
}
