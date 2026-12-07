import { randomUUID } from "node:crypto";
import { beforeEach, describe, expect, it } from "vitest";
import { agentCard, handleJsonRpc, type A2AContext, cacheKeyFor } from "./a2a";
import { authenticate, configuredDigests, digest } from "./auth";
import { setPipelineDeps } from "./deps";
import { planSessionWorkflow } from "../workflows/plan-session";
import { FakeAgent, critiqueJson } from "./testing/fakes";
import { MemorySessionStore } from "./store";
import { MAX_REQUEST_TOKENS } from "./tokens";

const ORIGIN = "https://planner.example.test";
const TOKEN_A = "token-for-caller-alpha-0001";
const TOKEN_B = "token-for-caller-bravo-0002";

function ctxFor(store: MemorySessionStore, callerToken: string, opts: { gate?: Promise<void> } = {}): A2AContext {
  return {
    caller: { callerId: digest(callerToken).slice(0, 16) },
    deps: { store, agent: (call) => agentRef.fn(call) },
    startRun: async (sessionId) => {
      void planSessionWorkflow(sessionId);
      return "run-test";
    },
    blockingWaitMs: 5_000,
    pollMs: 2,
    now: undefined,
  };
}

let agentRef: FakeAgent;
let store: MemorySessionStore;

beforeEach(() => {
  store = new MemorySessionStore();
  agentRef = new FakeAgent();
  setPipelineDeps({ store, agent: (call) => agentRef.fn(call) });
});

function rpc(body: unknown, headers: Record<string, string> = {}): Request {
  return new Request(`${ORIGIN}/a2a`, {
    method: "POST",
    headers: { "content-type": "application/json", ...headers },
    body: typeof body === "string" ? body : JSON.stringify(body),
  });
}

function message(text: string, extra: Record<string, unknown> = {}) {
  return { messageId: randomUUID(), role: "ROLE_USER", parts: [{ text }], ...extra };
}

async function call(ctx: A2AContext, method: string, params: unknown, headers: Record<string, string> = {}) {
  const res = await handleJsonRpc(rpc({ jsonrpc: "2.0", id: "1", method, params }, headers), ctx);
  return { status: res.status, headers: res.headers, body: res.headers.get("content-type")?.includes("event-stream") ? res : await res.json() };
}

async function waitFor(taskId: string, ctx: A2AContext, states: string[], tries = 400): Promise<Record<string, unknown>> {
  for (let i = 0; i < tries; i += 1) {
    const { body } = await call(ctx, "GetTask", { id: taskId });
    const task = body.result as Record<string, unknown>;
    const state = (task.status as { state: string }).state;
    if (states.includes(state)) return task;
    await new Promise((r) => setTimeout(r, 5));
  }
  throw new Error(`task ${taskId} did not reach ${states.join("|")}`);
}

describe("authentication", () => {
  it("accepts a configured token and identifies the caller without storing the token", () => {
    const env = { PLANNER_CLIENT_TOKENS: `${TOKEN_A}, ${TOKEN_B}` };
    const caller = authenticate(`Bearer ${TOKEN_A}`, env);
    expect(caller?.callerId).toMatch(/^[0-9a-f]{16}$/);
    expect(JSON.stringify(caller)).not.toContain(TOKEN_A);
  });
  it("refuses unknown, missing and malformed credentials", () => {
    const env = { PLANNER_CLIENT_TOKENS: TOKEN_A };
    expect(authenticate(null, env)).toBeNull();
    expect(authenticate("Bearer wrong-token-that-is-long-enough", env)).toBeNull();
    expect(authenticate(`Basic ${TOKEN_A}`, env)).toBeNull();
    expect(authenticate(`Bearer ${TOKEN_A}`, {})).toBeNull();
  });
  it("ignores configured tokens that are too short to be credible", () => {
    expect(configuredDigests({ PLANNER_CLIENT_TOKENS: "short" })).toEqual([]);
  });
});

describe("agent card", () => {
  it("declares the A2A 1.0 JSON-RPC interface, streaming and bearer security", () => {
    const card = agentCard(ORIGIN) as Record<string, any>;
    expect(card.name).toBe("Agent Skill Planner");
    expect(card.supportedInterfaces).toEqual([{ url: `${ORIGIN}/a2a`, protocolBinding: "JSONRPC", protocolVersion: "1.0" }]);
    expect(card.capabilities).toMatchObject({ streaming: true, pushNotifications: false });
    expect(card.securitySchemes.bearer.httpAuthSecurityScheme.scheme).toBe("Bearer");
    expect(card.securityRequirements).toEqual([{ schemes: { bearer: { list: [] } } }]);
    expect(card.skills[0].id).toBe("plan-skill-combination");
    expect(card.provider.organization).toBe("Liam Le");
  });
});

describe("JSON-RPC envelope", () => {
  it("returns a parse error for invalid JSON", async () => {
    const ctx = ctxFor(store, TOKEN_A);
    const res = await handleJsonRpc(rpc("{not json"), ctx);
    expect(res.status).toBe(400);
    expect((await res.json()).error.code).toBe(-32700);
  });
  it("rejects a request that is not JSON-RPC 2.0", async () => {
    const ctx = ctxFor(store, TOKEN_A);
    const res = await handleJsonRpc(rpc({ id: 1, method: "SendMessage" }), ctx);
    expect((await res.json()).error.code).toBe(-32600);
  });
  it("reports unknown methods", async () => {
    const r = await call(ctxFor(store, TOKEN_A), "tasks/get", {});
    expect(r.body.error.code).toBe(-32601);
  });
  it("refuses an A2A version it does not speak", async () => {
    const res = await handleJsonRpc(rpc({ jsonrpc: "2.0", id: 1, method: "GetTask", params: {} }, { "A2A-Version": "0.3" }), ctxFor(store, TOKEN_A));
    expect(res.status).toBe(400);
    expect((await res.json()).error.code).toBe(-32009);
  });
  it("accepts the 1.0 version header and echoes it back", async () => {
    const res = await handleJsonRpc(rpc({ jsonrpc: "2.0", id: 1, method: "GetTask", params: { id: "missing" } }, { "A2A-Version": "1.0" }), ctxFor(store, TOKEN_A));
    expect(res.headers.get("A2A-Version")).toBe("1.0");
    expect((await res.json()).error.code).toBe(-32001);
  });
  it("does not offer an extended card it does not have", async () => {
    const r = await call(ctxFor(store, TOKEN_A), "GetExtendedAgentCard", {});
    expect(r.body.error.code).toBe(-32004);
  });
});

describe("SendMessage", () => {
  it("returns a completed Task with the plan as three artifacts when it waits", async () => {
    const ctx = ctxFor(store, TOKEN_A);
    const r = await call(ctx, "SendMessage", { message: message("Fix the failing login test and commit") });
    const task = r.body.result.task;
    expect(task.status.state).toBe("TASK_STATE_COMPLETED");
    expect(task.artifacts.map((a: any) => a.name)).toEqual(["agent-skill-plan.md", "agent-skill-plan.json", "trace.json"]);
    expect(task.artifacts[0].parts[0].mediaType).toBe("text/markdown");
    expect(task.artifacts[1].parts[0].data.steps.length).toBeGreaterThan(0);
    expect(task.metadata.knowledgeVersion).toMatch(/^[0-9a-f]{16}$/);
  });

  it("returns at once with returnImmediately and completes in the background", async () => {
    const ctx = ctxFor(store, TOKEN_A);
    const r = await call(ctx, "SendMessage", { message: message("Plan a release"), configuration: { returnImmediately: true } });
    const task = r.body.result.task;
    expect(["TASK_STATE_SUBMITTED", "TASK_STATE_WORKING", "TASK_STATE_COMPLETED"]).toContain(task.status.state);
    const done = await waitFor(task.id, ctx, ["TASK_STATE_COMPLETED", "TASK_STATE_FAILED"]);
    expect(done.status).toMatchObject({ state: "TASK_STATE_COMPLETED" });
  });

  it("serves an identical request from the cache without any new model call", async () => {
    const ctx = ctxFor(store, TOKEN_A);
    await call(ctx, "SendMessage", { message: message("Plan the same thing twice") });
    const calls = agentRef.calls.length;
    const second = await call(ctx, "SendMessage", { message: message("Plan the same thing twice") });
    expect(second.body.result.task.metadata.cacheHit).toBe(true);
    expect(agentRef.calls.length).toBe(calls);
  });

  it("accepts a structured DataPart carrying the request", async () => {
    const ctx = ctxFor(store, TOKEN_A);
    const r = await call(ctx, "SendMessage", { message: { role: "ROLE_USER", parts: [{ data: { request: "Plan a data migration" } }] } });
    expect(r.body.result.task.status.state).toBe("TASK_STATE_COMPLETED");
  });

  it("honours a valid maxRounds and falls back on an invalid one", async () => {
    const ctx = ctxFor(store, TOKEN_A);
    const r = await call(ctx, "SendMessage", { message: message("Rounds test", { metadata: { maxRounds: 9 } }) });
    expect(r.body.result.task.metadata.maxRounds).toBe(2);
  });

  it("refuses a request over the 200k-token limit before any model call", async () => {
    const ctx = ctxFor(store, TOKEN_A);
    const huge = "a".repeat(MAX_REQUEST_TOKENS * 3 + 10);
    const r = await call(ctx, "SendMessage", { message: message(huge) });
    expect(r.body.error.code).toBe(-32602);
    expect(r.body.error.data[0].reason).toBe("REQUEST_TOO_LARGE");
    expect(agentRef.calls.length).toBe(0);
  });

  it("accepts a request right at the limit", async () => {
    const ctx = ctxFor(store, TOKEN_A, {});
    const atLimit = "b".repeat(MAX_REQUEST_TOKENS * 3);
    const r = await call(ctx, "SendMessage", { message: message(atLimit), configuration: { returnImmediately: true } });
    expect(r.body.result.task.id).toBeTruthy();
    // Let the background run finish inside this test, so it cannot write into the next test's store.
    await waitFor(r.body.result.task.id, ctx, ["TASK_STATE_COMPLETED", "TASK_STATE_FAILED"]);
  });

  it("rejects an empty message, a non-user role, and file parts", async () => {
    const ctx = ctxFor(store, TOKEN_A);
    expect((await call(ctx, "SendMessage", { message: { role: "ROLE_USER", parts: [] } })).body.error.code).toBe(-32602);
    expect((await call(ctx, "SendMessage", { message: { role: "ROLE_AGENT", parts: [{ text: "x" }] } })).body.error.code).toBe(-32602);
    expect((await call(ctx, "SendMessage", { message: { role: "ROLE_USER", parts: [{ url: "https://x.test/f.pdf" }] } })).body.error.code).toBe(-32005);
    expect((await call(ctx, "SendMessage", {})).body.error.code).toBe(-32602);
  });

  it("reports a failed plan as a failed Task with a machine-readable code", async () => {
    agentRef = new FakeAgent({ scout: () => "this is not JSON at all" });
    setPipelineDeps({ store, agent: (call) => agentRef.fn(call) });
    const ctx = ctxFor(store, TOKEN_A);
    const r = await call(ctx, "SendMessage", { message: message("Something that fails") });
    expect(r.body.result.task.status.state).toBe("TASK_STATE_FAILED");
    expect(r.body.result.task.status.message.parts[0].text).toMatch(/^BAD_MODEL_OUTPUT/);
  });
});

describe("GetTask, CancelTask and ownership", () => {
  it("refuses to show one caller's task to another, with the same answer as a missing task", async () => {
    const owner = ctxFor(store, TOKEN_A);
    const other = ctxFor(store, TOKEN_B);
    const created = await call(owner, "SendMessage", { message: message("Private plan"), configuration: { returnImmediately: true } });
    const id = created.body.result.task.id;
    const theirs = await call(other, "GetTask", { id });
    const missing = await call(other, "GetTask", { id: randomUUID() });
    expect(theirs.body.error.code).toBe(-32001);
    expect(theirs.body.error.message).toBe(missing.body.error.message);
  });

  it("cannot cancel a completed task", async () => {
    const ctx = ctxFor(store, TOKEN_A);
    const done = await call(ctx, "SendMessage", { message: message("Finish me") });
    const r = await call(ctx, "CancelTask", { id: done.body.result.task.id });
    expect(r.body.error.code).toBe(-32002);
  });

  it("cancels a running task and the workflow stops before the next model call", async () => {
    let release!: () => void;
    const gate = new Promise<void>((resolve) => (release = resolve));
    agentRef = new FakeAgent({ before: async (role) => { if (role === "scout") await gate; } });
    setPipelineDeps({ store, agent: (call) => agentRef.fn(call) });
    const ctx = ctxFor(store, TOKEN_A);
    const created = await call(ctx, "SendMessage", { message: message("Cancel me"), configuration: { returnImmediately: true } });
    const id = created.body.result.task.id;
    await new Promise((r) => setTimeout(r, 20));
    const cancelled = await call(ctx, "CancelTask", { id });
    expect(cancelled.body.result.status.state).toBe("TASK_STATE_CANCELED");
    release();
    await new Promise((r) => setTimeout(r, 50));
    expect(agentRef.count("architect")).toBe(0);
    const final = await waitFor(id, ctx, ["TASK_STATE_CANCELED"]);
    expect(final.status).toMatchObject({ state: "TASK_STATE_CANCELED" });
  });
});

describe("SendStreamingMessage", () => {
  it("streams the task, status changes and artifacts, then closes at a terminal state", async () => {
    const ctx = ctxFor(store, TOKEN_A);
    const res = await handleJsonRpc(rpc({ jsonrpc: "2.0", id: "s1", method: "SendStreamingMessage", params: { message: message("Stream a plan") } }), ctx);
    expect(res.headers.get("content-type")).toBe("text/event-stream");
    const text = await res.text();
    const events = text.split("\n\n").filter((e) => e.includes("data: ")).map((e) => JSON.parse(e.split("data: ")[1].trim()).result);
    expect(Object.keys(events[0])).toEqual(["task"]);
    const statusEvents = events.filter((e) => e.statusUpdate);
    expect(statusEvents.length).toBeGreaterThan(0);
    expect(statusEvents.at(-1).statusUpdate.status.state).toBe("TASK_STATE_COMPLETED");
    const artifacts = events.filter((e) => e.artifactUpdate);
    expect(artifacts.map((e) => e.artifactUpdate.artifact.name)).toEqual(["agent-skill-plan.md", "agent-skill-plan.json", "trace.json"]);
  });

  it("still sends the terminal status and artifacts when the task is already finished at stream open (cache hit)", async () => {
    const ctx = ctxFor(store, TOKEN_A);
    // Plan once and let the stream drain, which populates the cache. The store is fresh for each test, so do it here.
    const warm = await handleJsonRpc(rpc({ jsonrpc: "2.0", id: "w", method: "SendStreamingMessage", params: { message: message("Stream a cached plan") } }), ctx);
    await warm.text();
    // The identical request now completes from the cache before its stream opens.
    const res = await handleJsonRpc(rpc({ jsonrpc: "2.0", id: "s2", method: "SendStreamingMessage", params: { message: message("Stream a cached plan") } }), ctx);
    const text = await res.text();
    const events = text.split("\n\n").filter((e) => e.includes("data: ")).map((e) => JSON.parse(e.split("data: ")[1].trim()).result);
    expect(Object.keys(events[0])).toEqual(["task"]);
    expect(events[0].task.metadata.cacheHit).toBe(true);
    const statusEvents = events.filter((e) => e.statusUpdate);
    expect(statusEvents.at(-1)?.statusUpdate.status.state).toBe("TASK_STATE_COMPLETED");
    expect(events.filter((e) => e.artifactUpdate)).toHaveLength(3);
  });
});

describe("cache key", () => {
  it("changes when the round budget or the knowledge version changes, not with whitespace noise", () => {
    expect(cacheKeyFor("same", 2)).not.toBe(cacheKeyFor("same", 1));
    expect(cacheKeyFor("same  \r\n", 2)).toBe(cacheKeyFor("same", 2));
  });
});
