import { createServer, type Server } from "node:http";
import type { AddressInfo } from "node:net";
import { afterAll, beforeAll, beforeEach, describe, expect, it } from "vitest";
import { callAgent, NimHttpError, NimUnavailableError } from "./agent";
import { NimPool } from "./pool";

// A local stand-in for the NIM chat endpoint. It records the key used for each request and answers by script.
type Seen = { auth: string; model: string; cacheKey: string; stream: boolean };
let server: Server;
let url: string;
let seen: Seen[] = [];
let script: (auth: string, model: string) => { status: number; body?: string; retryAfter?: string } = () => ({ status: 200 });

function sse(text: string): string {
  const parts = text.match(/.{1,12}/gs) ?? [];
  return parts.map((p) => `data: ${JSON.stringify({ choices: [{ delta: { content: p }, finish_reason: null }] })}\n\n`).join("") +
    `data: ${JSON.stringify({ choices: [{ delta: {}, finish_reason: "stop" }] })}\n\ndata: [DONE]\n\n`;
}

beforeAll(async () => {
  server = createServer((req, res) => {
    let raw = "";
    req.on("data", (c) => (raw += c));
    req.on("end", () => {
      const body = JSON.parse(raw) as { model: string; stream: boolean; prompt_cache_key: string };
      const auth = String(req.headers.authorization ?? "");
      seen.push({ auth, model: body.model, cacheKey: body.prompt_cache_key, stream: body.stream });
      const out = script(auth, body.model);
      if (out.status !== 200) {
        res.writeHead(out.status, out.retryAfter ? { "retry-after": out.retryAfter } : {});
        res.end(out.body ?? "");
        return;
      }
      res.writeHead(200, { "content-type": "text/event-stream" });
      res.end(sse(out.body ?? "{\"ok\":true}"));
    });
  });
  await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", () => resolve()));
  url = `http://127.0.0.1:${(server.address() as AddressInfo).port}/v1/chat/completions`;
});

afterAll(() => new Promise<void>((resolve) => server.close(() => resolve())));

beforeEach(() => {
  seen = [];
  script = () => ({ status: 200 });
});

const call = { role: "scout", system: "sys", user: "hello", cacheKey: "agent-skill-planner:test:scout" };

describe("callAgent over HTTP", () => {
  it("streams the reply back as text and sends a stable prompt-cache key", async () => {
    const pool = new NimPool(["key-one-aaaaaaaa"]);
    script = () => ({ status: 200, body: "{\"candidates\":[]}" });
    const reply = await callAgent(call, { pool, url, models: ["m/primary"] });
    expect(reply.text).toBe("{\"candidates\":[]}");
    expect(reply.model).toBe("m/primary");
    expect(seen[0]).toMatchObject({ auth: "Bearer key-one-aaaaaaaa", model: "m/primary", cacheKey: "agent-skill-planner:test:scout", stream: true });
  });

  it("rotates to another key after a 429, and skips the cooled key on the next call", async () => {
    const pool = new NimPool(["key-one-aaaaaaaa", "key-two-bbbbbbbb"], () => 1_000, () => 0);
    // Whichever key is used first is rate-limited; everything after that succeeds.
    script = (_auth, _model) => (seen.length === 1 ? { status: 429, retryAfter: "30" } : { status: 200, body: "ok" });
    const first = await callAgent(call, { pool, url, models: ["m/primary"] });
    expect(first.text).toBe("ok");
    expect(seen.length).toBe(2);
    const [limited, retried] = seen.map((s) => s.auth);
    expect(retried).not.toBe(limited);
    // The limited key is cooling, so the next call goes straight to the other key.
    await callAgent(call, { pool, url, models: ["m/primary"] });
    expect(seen.slice(2).every((s) => s.auth === retried)).toBe(true);
  });

  it("falls back to the second model when the first is overloaded", async () => {
    const pool = new NimPool(["key-one-aaaaaaaa"], () => 1_000, () => 0);
    script = (_auth, model) => (model === "m/primary" ? { status: 503 } : { status: 200, body: "fallback-reply" });
    const reply = await callAgent(call, { pool, url, models: ["m/primary", "m/secondary"] });
    expect(reply.text).toBe("fallback-reply");
    expect(reply.model).toBe("m/primary");
    expect(seen.some((s) => s.model === "m/secondary")).toBe(true);
  });

  it("surfaces a hard upstream error as NimHttpError, not as an empty answer", async () => {
    const pool = new NimPool(["key-one-aaaaaaaa"], () => 1_000, () => 0);
    script = () => ({ status: 400, body: "bad" });
    await expect(callAgent(call, { pool, url, models: ["m/primary"] })).rejects.toBeInstanceOf(NimHttpError);
  });

  it("refuses to call at all when no key is configured", async () => {
    const pool = new NimPool([]);
    await expect(callAgent(call, { pool, url, models: ["m/primary"] })).rejects.toBeInstanceOf(NimUnavailableError);
    expect(seen.length).toBe(0);
  });
});
