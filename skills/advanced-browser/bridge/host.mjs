#!/usr/bin/env node
// Native messaging host. Chrome starts this process when the extension calls connectNative. It
// relays framed messages from Chrome to the local socket of the MCP server, and back.

import net from "node:net";
import { FrameDecoder, LineDecoder, encodeFrame } from "./framing.mjs";
import { runtimeDir, socketPath, readOrCreateToken } from "./paths.mjs";

const dir = runtimeDir();
const socket = net.connect(socketPath(dir));
const lines = new LineDecoder();
const frames = new FrameDecoder();

socket.on("connect", () => socket.write(`${JSON.stringify({ hello: readOrCreateToken(dir) })}\n`));
socket.on("data", (chunk) => {
  for (const message of lines.push(chunk)) {
    if (message.ready) continue;
    try { process.stdout.write(encodeFrame(message)); } catch (error) {
      process.stdout.write(encodeFrame({ v: 1, id: message.id, ok: false, error: { code: "INTERNAL", message: error.message } }));
    }
  }
});
socket.on("close", () => process.exit(0));
socket.on("error", (error) => {
  // The MCP server is not running yet. Tell the extension, then leave; it reconnects later.
  process.stdout.write(encodeFrame({ v: 1, event: "bridge.unavailable", data: { message: error.code || error.message } }));
  process.exit(0);
});

process.stdin.on("data", (chunk) => {
  let messages;
  try { messages = frames.push(chunk); } catch { process.exit(1); }
  for (const message of messages) socket.write(`${JSON.stringify(message)}\n`);
});
process.stdin.on("end", () => { socket.end(); process.exit(0); });
