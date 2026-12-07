import { randomUUID } from "node:crypto";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { handleJsonRpc, type A2AContext } from "../a2a";
import { setPipelineDeps } from "../deps";
import { NimHttpError, NimUnavailableError } from "../nim/agent";
import { NimPool } from "../nim/pool";
import { planSessionWorkflow } from "../../workflows/plan-session";
import { FakeAgent } from "../testing/fakes";
import { MemorySessionStore } from "../store";
import { readPlan, submitPlan, PlanError } from "./plan";
import { CHAT_SYSTEM, MAX_TURNS, MAX_TURN_CHARS, READY_MARKER, TurnError, chatMessages, cleanTurns, readyTask } from "./prompt";
import { VISITOR_COOKIE, callerFor, clientIp, ipKey, visitorFrom } from "./identity";
import { CHAT_LIMIT, FallbackCounterStore, MemoryCounterStore, MongoCounterStore, PLAN_LIMIT, consume, type CounterStore } from "./limit";
import { streamChat } from "./stream";

const ORIGIN = "https://planner.example.test";
const KEY = "local-test-key-0000000000000000";

describe("prompt helpers", () => {
  it("keeps the trimmed turns and only the most recent ones", () => {
    const input = Array.from({ length: MAX_TURNS + 3 }, (_, index) => ({
      role: index % 2 === 0 ? "user" : "assistant",
      text: `  turn ${index}  `,
    }));
    // The last item is index MAX_TURNS + 2, which is even, so it is a user turn.
    const turns = cleanTurns(input);
    expect(turns).toHaveLength(MAX_TURNS);
    expect(turns[turns.length - 1]).toEqual({ role: "user", text: `turn ${MAX_TURNS + 2}` });
  });

  it("refuses malformed input with a visitor-facing message", () => {
    expect(() => cleanTurns(null)).toThrow(TurnError);
    expect(() => cleanTurns([])).toThrow("Send at least one message.");
    expect(() => cleanTurns(["hello"])).toThrow("Each message must be an object.");
    expect(() => cleanTurns([{ role: "system", text: "x" }])).toThrow("role of user or assistant");
    expect(() => cleanTurns([{ role: "user", text: 42 }])).toThrow("needs text");
    expect(() => cleanTurns([{ role: "user", text: "   " }])).toThrow("cannot be empty");
    expect(() => cleanTurns([{ role: "user", text: "x".repeat(MAX_TURN_CHARS + 1) }])).toThrow(`limited to ${MAX_TURN_CHARS}`);
  });

  it("requires the last message to come from the visitor", () => {
    expect(() => cleanTurns([{ role: "user", text: "hi" }, { role: "assistant", text: "hello" }])).toThrow("must be the visitor's");
  });

  it("accepts a message exactly at the character limit", () => {
    expect(cleanTurns([{ role: "user", text: "x".repeat(MAX_TURN_CHARS) }])).toHaveLength(1);
  });

  it("puts the system prompt first and keeps the turn order", () => {
    const messages = chatMessages([
      { role: "user", text: "Plan a migration" },
      { role: "assistant", text: "What is the repository?" },
    ]);
    expect(messages[0]).toEqual({ role: "system", content: CHAT_SYSTEM });
    expect(messages.slice(1)).toEqual([
      { role: "user", content: "Plan a migration" },
      { role: "assistant", content: "What is the repository?" },
    ]);
    expect(CHAT_SYSTEM.startsWith("PLANNER CHAT.")).toBe(true);
  });

  it("returns the request only after the ready marker", () => {
    expect(readyTask("Still asking a question?")).toBeNull();
    expect(readyTask(`Ready.\n${READY_MARKER}\n`)).toBeNull();
    expect(readyTask(`Ready.\n${READY_MARKER}\nBuild the export.\nUse the queue.`)).toBe("Build the export.\nUse the queue.");
  });
});

describe("visitor identity", () => {
  const request = (headers: Record<string, string> = {}, url = `${ORIGIN}/api/chat`) => new Request(url, { headers });

  it("issues a random HttpOnly cookie to a new visitor on HTTPS", () => {
    const visitor = visitorFrom(request());
    expect(visitor.id).toMatch(/^[a-f0-9]{32}$/);
    expect(visitor.setCookie).toContain(`${VISITOR_COOKIE}=${visitor.id}`);
    expect(visitor.setCookie).toContain("HttpOnly");
    expect(visitor.setCookie).toContain("SameSite=Lax");
    expect(visitor.setCookie).toContain("Path=/");
    expect(visitor.setCookie).toContain("Max-Age=2592000");
    expect(visitor.setCookie).toContain("Secure");
  });

  it("omits Secure on plain HTTP so local development still receives the cookie", () => {
    const visitor = visitorFrom(request({}, "http://127.0.0.1:3200/api/chat"));
    expect(visitor.setCookie).not.toContain("Secure");
  });

  it("reuses the id from an existing cookie and sets no new cookie", () => {
    const id = "0123456789abcdef0123456789abcdef";
    const visitor = visitorFrom(request({ cookie: `other=1; ${VISITOR_COOKIE}=${id}` }));
    expect(visitor).toEqual({ id, setCookie: null });
  });

  it("ignores a malformed cookie and issues a fresh one", () => {
    const visitor = visitorFrom(request({ cookie: `${VISITOR_COOKIE}=not-a-valid-id` }));
    expect(visitor.setCookie).not.toBeNull();
    expect(visitor.id).not.toBe("not-a-valid-id");
  });

  it("maps a visitor to a stable caller identity that does not contain the visitor id", () => {
    const id = "0123456789abcdef0123456789abcdef";
    const caller = callerFor(id);
    expect(caller.callerId).toMatch(/^web:[0-9a-f]{24}$/);
    expect(caller).toEqual(callerFor(id));
    expect(caller.callerId).not.toContain(id);
    expect(callerFor("fedcba9876543210fedcba9876543210").callerId).not.toBe(caller.callerId);
  });

  it("takes the first forwarded address and hashes it into a rate-limit key", () => {
    expect(clientIp(request({ "x-forwarded-for": "203.0.113.9, 10.0.0.1" }))).toBe("203.0.113.9");
    expect(clientIp(request({ "x-real-ip": "198.51.100.4" }))).toBe("198.51.100.4");
    expect(clientIp(request())).toBe("unknown");
    expect(ipKey("203.0.113.9")).toMatch(/^[0-9a-f]{32}$/);
    expect(ipKey("203.0.113.9")).not.toContain("203.0.113.9");
  });
});

describe("rate limits", () => {
  const T0 = Date.UTC(2026, 0, 1, 12, 0, 0);

  it("allows the plan allowance and refuses the next request in the same window", async () => {
    const store = new MemoryCounterStore(() => T0);
    const decisions = [];
    for (let i = 0; i < PLAN_LIMIT.limit + 1; i += 1) {
      decisions.push(await consume(store, "203.0.113.9", PLAN_LIMIT, T0));
    }
    expect(decisions.slice(0, PLAN_LIMIT.limit).every((d) => d.allowed)).toBe(true);
    const refused = decisions[PLAN_LIMIT.limit];
    expect(refused.allowed).toBe(false);
    expect(refused.remaining).toBe(0);
    expect(refused.retryAfterSec).toBeGreaterThan(0);
  });

  it("counts each address separately", async () => {
    const store = new MemoryCounterStore(() => T0);
    for (let i = 0; i < CHAT_LIMIT.limit; i += 1) await consume(store, "203.0.113.9", CHAT_LIMIT, T0);
    expect((await consume(store, "198.51.100.4", CHAT_LIMIT, T0)).allowed).toBe(true);
  });

  it("starts a new fixed window after the window ends", async () => {
    const store = new MemoryCounterStore(() => T0);
    for (let i = 0; i < PLAN_LIMIT.limit; i += 1) await consume(store, "203.0.113.9", PLAN_LIMIT, T0);
    expect((await consume(store, "203.0.113.9", PLAN_LIMIT, T0)).allowed).toBe(false);
    const nextDay = T0 + PLAN_LIMIT.windowMs + 1000;
    expect((await consume(store, "203.0.113.9", PLAN_LIMIT, nextDay)).allowed).toBe(true);
  });

  it("reports the seconds until the window resets", async () => {
    const store = new MemoryCounterStore(() => T0);
    const now = T0 + 10_000;
    for (let i = 0; i < CHAT_LIMIT.limit; i += 1) await consume(store, "203.0.113.9", CHAT_LIMIT, now);
    const refused = await consume(store, "203.0.113.9", CHAT_LIMIT, now);
    const windowEnd = Math.floor(now / CHAT_LIMIT.windowMs) * CHAT_LIMIT.windowMs + CHAT_LIMIT.windowMs;
    expect(refused.retryAfterSec).toBe(Math.ceil((windowEnd - now) / 1000));
  });

  it("evicts expired memory counters as time passes", async () => {
    let clock = T0;
    const store = new MemoryCounterStore(() => clock);
    await store.increment("old", new Date(T0 + 1000));
    clock = T0 + 5000;
    expect(await store.increment("old", new Date(T0 + 9000))).toBe(1);
  });

  it("uses the MongoDB store's counter and maps both result shapes", async () => {
    const findOneAndUpdate = vi.fn(async () => ({ value: { _id: "k", count: 3, expiresAt: new Date() } }));
    const createIndex = vi.fn(async () => "expiresAt_1");
    const collection = { createIndex, findOneAndUpdate } as unknown as ConstructorParameters<typeof MongoCounterStore>[0];
    const store = new MongoCounterStore(collection);
    expect(await store.increment("k", new Date())).toBe(3);
    expect(createIndex).toHaveBeenCalledWith({ expiresAt: 1 }, { expireAfterSeconds: 0 });
    await store.increment("k", new Date());
    expect(createIndex).toHaveBeenCalledTimes(1);

    const bare = { createIndex, findOneAndUpdate: vi.fn(async () => ({ _id: "k", count: 7, expiresAt: new Date() })) };
    const bareStore = new MongoCounterStore(bare as unknown as ConstructorParameters<typeof MongoCounterStore>[0]);
    expect(await bareStore.increment("k", new Date())).toBe(7);

    const empty = { createIndex, findOneAndUpdate: vi.fn(async () => ({ value: null })) };
    expect(await new MongoCounterStore(empty as unknown as ConstructorParameters<typeof MongoCounterStore>[0]).increment("k", new Date())).toBe(1);
  });

  it("falls back to memory when MongoDB fails, and reports the failure", async () => {
    const failing: CounterStore = { increment: async () => { throw new Error("connection refused"); } };
    const memory = new MemoryCounterStore(() => T0);
    const onError = vi.fn();
    const store = new FallbackCounterStore(failing, memory, onError);
    const expires = new Date(T0 + 60_000);
    expect(await store.increment("k", expires)).toBe(1);
    expect(await store.increment("k", expires)).toBe(2);
    expect(onError).toHaveBeenCalledTimes(2);
  });

  it("uses memory directly when no primary store is configured", async () => {
    const memory = new MemoryCounterStore(() => T0);
    const store = new FallbackCounterStore(null, memory);
    expect(await store.increment("k", new Date(T0 + 60_000))).toBe(1);
  });
});

describe("streamChat", () => {
  const sse = (chunks: string[]) => new Response(chunks.join(""), { status: 200, headers: { "content-type": "text/event-stream" } });
  const pool = () => new NimPool([KEY]);

  it("streams each delta to the caller and returns the whole reply", async () => {
    const seen: string[] = [];
    const fetchImpl = vi.fn(async () =>
      sse([
        'data: {"choices":[{"delta":{"content":"Hel"}}]}\n\n',
        'data: {"choices":[{"delta":{"content":"lo"}}]}\n\n',
        'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\n',
        "data: [DONE]\n\n",
      ]),
    ) as unknown as typeof fetch;
    const result = await streamChat([{ role: "user", content: "hi" }], (text) => seen.push(text), {
      pool: pool(),
      fetchImpl,
      models: ["model-one"],
      url: "http://127.0.0.1:9/v1/chat/completions",
    });
    expect(result).toEqual({ text: "Hello", model: "model-one" });
    expect(seen).toEqual(["Hel", "lo"]);
    const [url, init] = (fetchImpl as unknown as ReturnType<typeof vi.fn>).mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("http://127.0.0.1:9/v1/chat/completions");
    const body = JSON.parse(String(init.body)) as { model: string; messages: unknown[]; max_tokens: number };
    expect(body.model).toBe("model-one");
    expect(body.messages).toHaveLength(1);
    expect(body.max_tokens).toBe(700);
  });

  it("handles a stream split across network chunks", async () => {
    const fetchImpl = (async () =>
      sse(['data: {"choices":[{"delta":{"content":"Split"', '}}]}\n\ndata: {"choices":[{"delta":{"content":" reply"}}]}\n\n'])) as unknown as typeof fetch;
    const result = await streamChat([{ role: "user", content: "hi" }], () => undefined, { pool: pool(), fetchImpl, models: ["m"], url: "http://x/y" });
    expect(result.text).toBe("Split reply");
  });

  it("refuses when no NIM key is configured", async () => {
    await expect(streamChat([{ role: "user", content: "hi" }], () => undefined, { pool: new NimPool([]) })).rejects.toThrow(NimUnavailableError);
  });

  it("reports an upstream HTTP failure without the body", async () => {
    const fetchImpl = (async () => new Response("rate limited", { status: 429 })) as unknown as typeof fetch;
    await expect(
      streamChat([{ role: "user", content: "hi" }], () => undefined, { pool: pool(), fetchImpl, models: ["m"], url: "http://x/y" }),
    ).rejects.toThrow(NimHttpError);
  });

  it("refuses an empty reply rather than returning nothing", async () => {
    const fetchImpl = (async () => sse(["data: [DONE]\n\n"])) as unknown as typeof fetch;
    await expect(
      streamChat([{ role: "user", content: "hi" }], () => undefined, { pool: pool(), fetchImpl, models: ["m"], url: "http://x/y" }),
    ).rejects.toThrow("empty chat reply");
  });
});

describe("planner chat submission and polling", () => {
  let store: MemorySessionStore;
  let agent: FakeAgent;

  const ctxFor = (): A2AContext => ({
    caller: { callerId: callerFor("0123456789abcdef0123456789abcdef").callerId },
    deps: { store, agent: (call) => agent.fn(call) },
    startRun: async (sessionId) => {
      void planSessionWorkflow(sessionId);
      return "run-chat";
    },
    blockingWaitMs: 0,
    pollMs: 2,
    now: undefined,
  });

  beforeEach(() => {
    store = new MemorySessionStore();
    agent = new FakeAgent();
    setPipelineDeps({ store, agent: (call) => agent.fn(call) });
  });

  it("refuses an empty request before any model call", async () => {
    await expect(submitPlan("   ", ctxFor())).rejects.toMatchObject({ status: 400 });
  });

  it("refuses a request over the token limit with 413", async () => {
    await expect(submitPlan("a".repeat(600_001), ctxFor())).rejects.toMatchObject({ status: 413 });
  });

  it("returns a task at once and rejects ids that are not task ids", async () => {
    const view = await submitPlan("Plan the nightly export job so it streams 50k rows safely.", ctxFor());
    expect(view.taskId).toMatch(/^[0-9a-f-]{36}$/);
    expect(view.state).toMatch(/^TASK_STATE_/);
    await expect(readPlan("../../etc", ctxFor())).rejects.toMatchObject({ status: 404 });
    await expect(readPlan("x", ctxFor())).rejects.toBeInstanceOf(PlanError);
  });

  it("returns 404 for an unknown task and for a task owned by another visitor", async () => {
    const view = await submitPlan("Plan the nightly export job so it streams 50k rows safely.", ctxFor());
    const other: A2AContext = { ...ctxFor(), caller: { callerId: callerFor("fedcba9876543210fedcba9876543210").callerId } };
    await expect(readPlan(view.taskId, other)).rejects.toMatchObject({ status: 404 });
    await expect(readPlan(randomUUID(), ctxFor())).rejects.toMatchObject({ status: 404 });
  });

  it("is reachable through the A2A method table", async () => {
    const request = new Request(`${ORIGIN}/a2a`, {
      method: "POST",
      headers: { "content-type": "application/json", "A2A-Version": "1.0" },
      body: JSON.stringify({ jsonrpc: "2.0", id: "1", method: "GetTask", params: { id: randomUUID() } }),
    });
    const response = await handleJsonRpc(request, ctxFor());
    const body = (await response.json()) as { error?: { data?: { reason?: string }[] } };
    expect(body.error?.data?.some((item) => item.reason === "TASK_NOT_FOUND")).toBe(true);
  });
});
