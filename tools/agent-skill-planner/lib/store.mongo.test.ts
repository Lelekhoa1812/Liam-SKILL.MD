// Integration tests against a real MongoDB. They run only when MONGODB_URI_TEST is set, for example:
//   MONGODB_URI_TEST=mongodb://127.0.0.1:27117 npx vitest run lib/store.mongo.test.ts
import { randomUUID } from "node:crypto";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { getMongoClient, markMongoDown, resetMongoQuiet } from "./db/client";
import { setPipelineDeps } from "./deps";
import { FakeAgent } from "./testing/fakes";
import { knowledge } from "./knowledge";
import { cacheExpiryFrom, expiryFrom, MongoSessionStore, type SessionDoc, StoreUnavailableError } from "./store";
import { planSessionWorkflow } from "../workflows/plan-session";

const URI = process.env.MONGODB_URI_TEST?.trim();
const DB = `planner_test_${randomUUID().slice(0, 8)}`;

function sessionDoc(callerId = "caller-x"): SessionDoc {
  const now = new Date();
  return {
    sessionId: randomUUID(),
    contextId: randomUUID(),
    callerId,
    status: "submitted",
    phase: "intake",
    maxRounds: 2,
    cancelRequested: false,
    request: "Plan a database backup check",
    requestTokens: 10,
    knowledgeVersion: knowledge.version,
    cacheKey: randomUUID(),
    cacheHit: false,
    runId: null,
    steps: {},
    plan: null,
    artifacts: null,
    error: null,
    history: [],
    createdAt: now.toISOString(),
    updatedAt: now.toISOString(),
    expiresAt: expiryFrom(now, 30),
  };
}

describe.skipIf(!URI)("MongoSessionStore against a real database", () => {
  const store = new MongoSessionStore();

  beforeAll(() => {
    process.env.MONGODB_URI = URI;
    process.env.MONGODB_DB = DB;
    resetMongoQuiet();
  });
  afterAll(async () => {
    await getMongoClient().db(DB).dropDatabase().catch(() => undefined);
    await getMongoClient().close().catch(() => undefined);
    delete process.env.MONGODB_DB;
  });

  it("creates the TTL and unique indexes the design depends on", async () => {
    // Indexes are created lazily on the first store operation, so trigger one before inspecting them.
    await store.get(randomUUID());
    const indexes = await getMongoClient().db(DB).collection("planner_sessions").indexes();
    expect(indexes.some((i) => i.key?.expiresAt === 1 && i.expireAfterSeconds === 0)).toBe(true);
    const cacheIdx = await getMongoClient().db(DB).collection("planner_cache").indexes();
    expect(cacheIdx.some((i) => i.key?.cacheKey === 1 && i.unique === true)).toBe(true);
  });

  it("round-trips a session and caps its history at 200 entries", async () => {
    const doc = sessionDoc();
    await store.create(doc);
    for (let i = 0; i < 230; i += 1) await store.update(doc.sessionId, {}, { phase: "p", note: `n${i}` });
    const back = (await store.get(doc.sessionId))!;
    expect(back.history.length).toBe(200);
    expect(back.history.at(-1)!.note).toBe("n229");
  });

  it("saves checkpoints under keys that contain dots and dashes", async () => {
    const doc = sessionDoc();
    await store.create(doc);
    await store.saveStep(doc.sessionId, { key: "r1.architect", role: "architect", model: "m", ms: 5, text: "{}", createdAt: new Date().toISOString() });
    const back = (await store.get(doc.sessionId))!;
    expect(back.steps["r1_architect"]?.text).toBe("{}");
  });

  it("sets the cancel flag", async () => {
    const doc = sessionDoc();
    await store.create(doc);
    await store.requestCancel(doc.sessionId);
    expect((await store.get(doc.sessionId))!.cancelRequested).toBe(true);
  });

  it("stores plan cache entries and ignores expired ones", async () => {
    const live = { cacheKey: randomUUID(), sessionId: "s", plan: { steps: [] } as never, artifacts: { planMarkdown: "", planJson: "{}", trace: "{}" }, createdAt: new Date().toISOString(), expiresAt: cacheExpiryFrom(new Date()) };
    await store.putCache(live as never);
    expect(await store.getCache(live.cacheKey)).not.toBeNull();
    const stale = { ...live, cacheKey: randomUUID(), expiresAt: new Date(Date.now() - 1000).toISOString() };
    await store.putCache(stale as never);
    expect(await store.getCache(stale.cacheKey)).toBeNull();
  });

  it("refuses with StoreUnavailableError while Mongo is cooling down, and never silently drops a write", async () => {
    markMongoDown();
    await expect(store.create(sessionDoc())).rejects.toBeInstanceOf(StoreUnavailableError);
    resetMongoQuiet();
    const doc = sessionDoc();
    await store.create(doc);
    expect((await store.get(doc.sessionId))?.sessionId).toBe(doc.sessionId);
  });

  it("runs the whole durable workflow against the real database, and reuses checkpoints on re-run", async () => {
    const agent = new FakeAgent();
    setPipelineDeps({ store, agent: agent.fn });
    const doc = sessionDoc();
    await store.create(doc);
    const first = await planSessionWorkflow(doc.sessionId);
    expect(first.status).toBe("completed");
    const calls = agent.calls.length;
    const stored = (await store.get(doc.sessionId))!;
    expect(stored.artifacts?.planMarkdown).toContain("Skill loadout");
    // Finishing writes the cache entry for this request, so an identical request can be served from it.
    const cached = await store.getCache(doc.cacheKey);
    expect(cached?.sessionId).toBe(doc.sessionId);
    expect(cached?.artifacts.planMarkdown).toContain("Skill loadout");
    await planSessionWorkflow(doc.sessionId);
    expect(agent.calls.length).toBe(calls);
    setPipelineDeps(undefined);
  });
});
