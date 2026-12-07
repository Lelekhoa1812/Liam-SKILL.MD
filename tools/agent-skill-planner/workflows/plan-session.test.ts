import { randomUUID } from "node:crypto";
import { beforeEach, describe, expect, it } from "vitest";
import { knowledge } from "../lib/knowledge";
import { NimUnavailableError } from "../lib/nim/agent";
import { cancelSession, phaseFinish } from "../lib/planner/pipeline";
import { setPipelineDeps } from "../lib/deps";
import { critiqueJson, FakeAgent, scoutJson, validPlanJson, REAL } from "../lib/testing/fakes";
import { MemorySessionStore, type SessionDoc, expiryFrom } from "../lib/store";
import { planSessionWorkflow } from "./plan-session";

async function newSession(store: MemorySessionStore, request = "Fix the failing login test and commit", maxRounds = 2): Promise<string> {
  const sessionId = randomUUID();
  const now = new Date();
  const doc: SessionDoc = {
    sessionId,
    contextId: randomUUID(),
    callerId: "caller-a",
    status: "submitted",
    phase: "intake",
    maxRounds,
    cancelRequested: false,
    request,
    requestTokens: Math.ceil(request.length / 3),
    knowledgeVersion: knowledge.version,
    cacheKey: `k-${sessionId}`,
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
  await store.create(doc);
  return sessionId;
}

function wire(agent: FakeAgent) {
  const store = new MemorySessionStore();
  setPipelineDeps({ store, agent: agent.fn });
  return store;
}

beforeEach(() => setPipelineDeps(undefined));

describe("planSessionWorkflow: happy path", () => {
  it("completes with a rendered plan, the JSON plan and a trace", async () => {
    const agent = new FakeAgent();
    const store = wire(agent);
    const id = await newSession(store);
    const result = await planSessionWorkflow(id);
    expect(result).toEqual({ sessionId: id, status: "completed" });
    const session = (await store.get(id))!;
    expect(session.status).toBe("completed");
    expect(session.phase).toBe("done");
    expect(session.plan!.steps.map((s) => s.id)).toEqual(["S1", "S2", "S3"]);
    expect(session.artifacts!.planMarkdown).toContain("### 1. Skill loadout (ordered)");
    expect(session.artifacts!.planMarkdown).toContain("Wave 1");
    expect(JSON.parse(session.artifacts!.trace).decision.approved).toBe(true);
  });

  it("makes exactly one scout, one architect and one skeptic call when the first review approves", async () => {
    const agent = new FakeAgent();
    const store = wire(agent);
    await planSessionWorkflow(await newSession(store));
    expect([agent.count("scout"), agent.count("architect"), agent.count("skeptic"), agent.count("repair")]).toEqual([1, 1, 1, 0]);
  });

  it("writes the plan to the result cache for reuse", async () => {
    const agent = new FakeAgent();
    const store = wire(agent);
    const id = await newSession(store);
    await planSessionWorkflow(id);
    const session = (await store.get(id))!;
    const cached = await store.getCache(session.cacheKey);
    expect(cached?.sessionId).toBe(id);
    expect(cached?.plan.steps.length).toBe(3);
  });
});

describe("planSessionWorkflow: durability", () => {
  it("re-running a finished session makes no new model calls", async () => {
    const agent = new FakeAgent();
    const store = wire(agent);
    const id = await newSession(store);
    await planSessionWorkflow(id);
    const after = agent.calls.length;
    await planSessionWorkflow(id);
    expect(agent.calls.length).toBe(after);
  });

  it("resumes after a crash: finished checkpoints are reused, unfinished ones run", async () => {
    const agent = new FakeAgent({
      fail: { skeptic: (n) => (n === 1 ? new NimUnavailableError("down") : null) },
    });
    const store = wire(agent);
    const id = await newSession(store);
    const first = await planSessionWorkflow(id);
    expect(first.status).toBe("failed");
    const callsBefore = agent.calls.length;
    // Next attempt: scout and architect checkpoints exist, so only the skeptic runs again.
    const second = await planSessionWorkflow(id);
    expect(second.status).toBe("completed");
    const newCalls = agent.calls.slice(callsBefore).map((c) => c.role);
    expect(newCalls).toEqual(["skeptic"]);
  });
});

describe("planSessionWorkflow: review rounds", () => {
  it("revises after a major issue, then accepts the second draft", async () => {
    const agent = new FakeAgent({ skeptic: (n) => (n === 1 ? critiqueJson("major") : critiqueJson("approve")) });
    const store = wire(agent);
    const id = await planSessionWorkflow(await newSession(store)).then((r) => r.sessionId);
    const session = (await store.get(id))!;
    expect(session.status).toBe("completed");
    expect([agent.count("architect"), agent.count("skeptic")]).toEqual([2, 2]);
    expect(JSON.parse(session.artifacts!.trace).decision).toMatchObject({ round: 2, approved: true });
  });

  it("stops at maxRounds when a blocker remains, lowers confidence, and records an open question", async () => {
    const agent = new FakeAgent({ skeptic: () => critiqueJson("blocker") });
    const store = wire(agent);
    const id = await newSession(store, "Fix the login test", 2);
    await planSessionWorkflow(id);
    const session = (await store.get(id))!;
    expect(session.status).toBe("completed");
    expect(agent.count("architect")).toBe(2);
    expect(session.plan!.confidence).toBe("low");
    expect(session.plan!.openQuestions.join(" ")).toMatch(/blocker/);
  });

  it("treats an unreadable critique as not approved, never as approval", async () => {
    const agent = new FakeAgent({ skeptic: () => "I think it is fine" });
    const store = wire(agent);
    const id = await newSession(store, "Fix the login test", 1);
    await planSessionWorkflow(id);
    const session = (await store.get(id))!;
    expect(session.status).toBe("completed");
    expect(session.plan!.openQuestions.join(" ")).toMatch(/still reported/);
  });
});

describe("planSessionWorkflow: validation and repair", () => {
  it("repairs a plan that names an unknown skill, then completes", async () => {
    const bad = validPlanJson({ loadout: [{ skill: "made-up-skill", when: "always", stage: "during", references: [] }] });
    const agent = new FakeAgent({ architect: () => bad, repair: () => validPlanJson() });
    const store = wire(agent);
    const id = await newSession(store);
    await planSessionWorkflow(id);
    const session = (await store.get(id))!;
    expect(session.status).toBe("completed");
    expect(agent.count("repair")).toBe(1);
    expect(JSON.parse(session.artifacts!.trace).repairs).toEqual([{ attempt: 1, issuesBefore: expect.any(Number), issuesAfter: 0 }]);
  });

  it("fails with INVALID_PLAN when two repairs still do not validate", async () => {
    const bad = validPlanJson({ steps: [{ id: "S1", title: "x", skills: ["nope"], dependsOn: [], action: "a", gate: "g" }] });
    const agent = new FakeAgent({ architect: () => bad, repair: () => bad });
    const store = wire(agent);
    const id = await newSession(store);
    const result = await planSessionWorkflow(id);
    expect(result.status).toBe("failed");
    const session = (await store.get(id))!;
    expect(session.error?.code).toBe("INVALID_PLAN");
    expect(agent.count("repair")).toBe(2);
  });

  it("completes with a no-skill plan, without architect or skeptic calls, when no catalogue skill applies", async () => {
    const agent = new FakeAgent({ scout: () => scoutJson([]) });
    const store = wire(agent);
    const id = await newSession(store, "Write a short poem about the sea at dusk.");
    const result = await planSessionWorkflow(id);
    expect(result.status).toBe("completed");
    expect(agent.count("architect")).toBe(0);
    expect(agent.count("skeptic")).toBe(0);
    const stored = (await store.get(id))!;
    expect(stored.plan?.loadout).toEqual([]);
    expect(stored.artifacts?.planMarkdown).toContain("No skill in the catalogue applies");
  });

  it("fails with BAD_MODEL_OUTPUT only after the scout's retry also returns unreadable output", async () => {
    const agent = new FakeAgent({ scout: () => "{ { broken" });
    const store = wire(agent);
    const id = await newSession(store);
    const result = await planSessionWorkflow(id);
    expect(result.status).toBe("failed");
    expect(agent.count("scout")).toBe(2);
    expect((await store.get(id))!.error?.code).toBe("BAD_MODEL_OUTPUT");
  });

  it("uses the architect's retried reply when the first one is unreadable", async () => {
    const agent = new FakeAgent({ architect: (n) => (n === 1 ? "{ \"mission\": { broken" : validPlanJson()) });
    const store = wire(agent);
    const id = await newSession(store);
    const result = await planSessionWorkflow(id);
    expect(result.status).toBe("completed");
    expect(agent.count("architect")).toBe(2);
    expect((await store.get(id))!.plan?.steps.length).toBeGreaterThan(0);
  });

  it("recovers from one unreadable scout reply with a single retry", async () => {
    const agent = new FakeAgent({ scout: (n) => (n === 1 ? "{ { broken" : scoutJson([REAL.bugfix])) });
    const store = wire(agent);
    const id = await newSession(store);
    const result = await planSessionWorkflow(id);
    expect(result.status).toBe("completed");
    expect(agent.count("scout")).toBe(2);
  });

  it("drops invented skills from the scout's list and keeps the real ones", async () => {
    const agent = new FakeAgent({ scout: () => scoutJson(["not-a-skill", REAL.bugfix]) });
    const store = wire(agent);
    const id = await newSession(store);
    await planSessionWorkflow(id);
    const session = (await store.get(id))!;
    expect(session.status).toBe("completed");
    expect(JSON.parse(session.steps["shortlist"].text).candidates).toEqual([REAL.bugfix]);
  });
});

describe("planSessionWorkflow: failures and cancellation", () => {
  it("reports UPSTREAM_UNAVAILABLE when the model service is down", async () => {
    const agent = new FakeAgent({ fail: { scout: () => new NimUnavailableError("no keys") } });
    const store = wire(agent);
    const id = await newSession(store);
    const result = await planSessionWorkflow(id);
    expect(result.status).toBe("failed");
    expect((await store.get(id))!.error?.code).toBe("UPSTREAM_UNAVAILABLE");
  });

  it("does not call any model when the session was cancelled before it started", async () => {
    const agent = new FakeAgent();
    const store = wire(agent);
    const id = await newSession(store);
    await cancelSession({ store, agent: agent.fn }, id);
    const result = await planSessionWorkflow(id);
    expect(result.status).toBe("canceled");
    expect(agent.calls.length).toBe(0);
  });

  it("stops between steps when cancellation arrives mid-run", async () => {
    const store = new MemorySessionStore();
    const id = await newSession(store);
    const agent = new FakeAgent({
      before: async (role) => {
        if (role === "scout") await cancelSession({ store, agent: async () => ({ text: "", model: "", finish: null, ms: 0 }) }, id);
      },
    });
    setPipelineDeps({ store, agent: agent.fn });
    const result = await planSessionWorkflow(id);
    expect(result.status).toBe("canceled");
    expect(agent.count("architect")).toBe(0);
  });

  it("finish refuses to run when the session is cancelled", async () => {
    const store = new MemorySessionStore();
    const id = await newSession(store);
    await store.update(id, { cancelRequested: true });
    await expect(phaseFinish({ store, agent: async () => ({ text: "", model: "", finish: null, ms: 0 }) }, id)).rejects.toThrow(/cancelled/);
  });
});
