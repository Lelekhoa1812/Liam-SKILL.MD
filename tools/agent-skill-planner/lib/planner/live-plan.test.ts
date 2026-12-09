// Live quality run: the full durable planning workflow against real NVIDIA NIM.
// Skipped unless NVIDIA_NIM_LIVE=1. Writes each plan under LIVE_PLAN_OUT (default: a scratch folder)
// so the output can be reviewed by hand. Costs real quota: run on demand only.
import { mkdirSync, writeFileSync } from "node:fs";
import { randomUUID } from "node:crypto";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { callAgent } from "../nim/agent";
import { setPipelineDeps } from "../deps";
import { knowledge } from "../knowledge";
import { MemorySessionStore, expiryFrom, type SessionDoc } from "../store";
import { planSessionWorkflow } from "../../workflows/plan-session";

const LIVE = process.env.NVIDIA_NIM_LIVE === "1" && Boolean(process.env.NVIDIA_NIM_API_KEY_1?.trim());
const OUT = process.env.LIVE_PLAN_OUT ?? join(process.cwd(), ".live-plans");
const ONLY = process.env.LIVE_PLAN_ONLY?.split(",").map((s) => s.trim()).filter(Boolean);

export const LIVE_REQUESTS: { name: string; request: string; maxRounds?: number }[] = [
  {
    name: "login-bug",
    request:
      "Our Next.js login form accepts an expired session token. The test 'rejects expired tokens' in tests/auth.test.ts fails. " +
      "Fix the bug in lib/auth/session.ts so the test passes, keep the change minimal, and commit it with a clean message. " +
      "The commit must have no agent attribution lines. Run the full test suite before committing.",
  },
  {
    name: "vercel-release",
    request:
      "Ship release 2.3 of our Node API to Vercel production. Update CHANGELOG.md with the new entries, run the test suite, " +
      "deploy with a production build, then check the health endpoint and a smoke test. If the platform reports a rate limit, " +
      "wait for the advertised time before retrying. If the smoke test fails, roll back to the previous deployment and report.",
  },
  {
    name: "security-review",
    request:
      "Run a security review of our public REST API before launch. Check authentication, per-object authorisation, input validation, " +
      "rate limiting and dependency vulnerabilities against OWASP ASVS and the API Top 10. Report each finding with a severity, " +
      "fix it, and add a regression test for each fix.",
  },
  {
    name: "pdf-board-report",
    request:
      "Create a one-page executive PDF for the board summarising Q3 customer churn. Include a row of KPI tiles, a comparison table " +
      "of three retention options with scores, and a sources list. Use the company house style and check the print output.",
  },
  {
    name: "python-package-rename",
    request:
      "Our Python data pipeline package has modules with hyphens and camel case in their file names, so imports break. " +
      "Rename the modules to valid snake_case names, update every import, and make sure the tests still pass.",
  },
  {
    name: "off-topic",
    request: "Write a short poem about the sea at dusk.",
  },
  {
    name: "vague",
    request: "Help me with my project, it is not working and I am stuck.",
  },
];

function sessionDoc(request: string, maxRounds: number): SessionDoc {
  const now = new Date();
  const sessionId = randomUUID();
  return {
    sessionId,
    contextId: randomUUID(),
    callerId: "live-quality",
    status: "submitted",
    phase: "intake",
    maxRounds,
    cancelRequested: false,
    request,
    requestTokens: Math.ceil(request.length / 3),
    knowledgeVersion: knowledge.version,
    cacheKey: `live-${sessionId}`,
    cacheHit: false,
    runId: null,
    steps: {},
    plan: null,
    artifacts: null,
    error: null,
    history: [],
    createdAt: now.toISOString(),
    updatedAt: now.toISOString(),
    expiresAt: expiryFrom(now, 1),
  };
}

describe.skipIf(!LIVE)("live planning quality", () => {
  const selected = LIVE_REQUESTS.filter((r) => !ONLY || ONLY.includes(r.name));
  for (const item of selected) {
    it(
      `plans "${item.name}" on live NIM`,
      async () => {
        const store = new MemorySessionStore();
        setPipelineDeps({ store, agent: (call) => callAgent(call) });
        const doc = sessionDoc(item.request, item.maxRounds ?? 2);
        await store.create(doc);
        const started = Date.now();
        const result = await planSessionWorkflow(doc.sessionId);
        const seconds = Math.round((Date.now() - started) / 1000);
        const stored = (await store.get(doc.sessionId))!;
        setPipelineDeps(undefined);

        const dir = join(OUT, item.name);
        mkdirSync(dir, { recursive: true });
        const steps = Object.values(stored.steps).map((s) => ({ key: s.key, role: s.role, model: s.model, ms: s.ms, chars: s.text.length }));
        const summary = { name: item.name, status: stored.status, phase: stored.phase, seconds, result, error: stored.error, confidence: stored.plan?.confidence ?? null, steps };
        writeFileSync(join(dir, "summary.json"), JSON.stringify(summary, null, 2));
        for (const [key, value] of Object.entries(stored.steps)) writeFileSync(join(dir, `step-${key}.txt`), value.text);
        if (stored.artifacts) {
          writeFileSync(join(dir, "agent-skill-plan.md"), stored.artifacts.planMarkdown);
          writeFileSync(join(dir, "agent-skill-plan.json"), stored.artifacts.planJson);
          writeFileSync(join(dir, "trace.json"), stored.artifacts.trace);
        }
        console.log(`[live-plan] ${item.name}: status=${stored.status} phase=${stored.phase} seconds=${seconds} confidence=${stored.plan?.confidence ?? "-"} error=${stored.error?.code ?? "-"}`);
        expect(["completed", "failed"]).toContain(stored.status);
      },
      1_500_000,
    );
  }
});
