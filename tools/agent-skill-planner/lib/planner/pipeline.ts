// The planning pipeline. Each phase reads its inputs from the session store, reuses any checkpoint
// it already saved (so a retried or resumed workflow never repeats a finished model call), checks for
// cancellation, and writes its own checkpoint. The durable workflow calls these phases in order.

import { knowledge, catalogText, packBrief, skillNames } from "../knowledge";
import type { AgentCall, AgentReply } from "../nim/agent";
import { ARCHITECT_REVISE_SYSTEM, ARCHITECT_SYSTEM, REPAIR_SYSTEM, SCOUT_SYSTEM, SKEPTIC_SYSTEM } from "../agents/prompts";
import { normalisePlan, parseJsonReply, renderA2aPlan, validatePlan, type Plan, type PlanIssue } from "../plan";
import { cacheExpiryFrom, type CacheDoc, type SessionDoc, type SessionStore, type StepRecord, stepKey } from "../store";
import { MAX_REQUEST_TOKENS, estimateTokens } from "../tokens";

export type PipelineDeps = {
  store: SessionStore;
  agent: (call: AgentCall) => Promise<AgentReply>;
  now?: () => Date;
};

export const BRIEF_BUDGET_TOKENS = 16_000;
export const CRITIQUE_CONTEXT_TOKENS = 12_000;
export const MAX_CANDIDATES = 8;
export const MAX_REFERENCE_REQUESTS = 6;
export const MAX_REPAIRS = 2;

export class PipelineError extends Error {
  constructor(
    readonly code: "NOT_FOUND" | "INVALID_REQUEST" | "REQUEST_TOO_LARGE" | "UPSTREAM_UNAVAILABLE" | "BAD_MODEL_OUTPUT" | "INVALID_PLAN" | "INTERNAL",
    message: string,
  ) {
    super(message);
    this.name = "PipelineError";
  }
}

export class CancelledError extends Error {
  constructor() {
    super("session was cancelled");
    this.name = "CancelledError";
  }
}

const now = (deps: PipelineDeps) => (deps.now ?? (() => new Date()))();

export function validateRequest(text: string): { tokens: number } {
  const tokens = estimateTokens(text);
  if (!text.trim()) throw new PipelineError("INVALID_REQUEST", "the request is empty");
  if (tokens > MAX_REQUEST_TOKENS) {
    throw new PipelineError("REQUEST_TOO_LARGE", `the request is about ${tokens} tokens; the limit is ${MAX_REQUEST_TOKENS}`);
  }
  return { tokens };
}

export async function loadSession(deps: PipelineDeps, sessionId: string): Promise<SessionDoc> {
  const session = await deps.store.get(sessionId);
  if (!session) throw new PipelineError("NOT_FOUND", `no session ${sessionId}`);
  return session;
}

function assertNotCancelled(session: SessionDoc): void {
  if (session.cancelRequested) throw new CancelledError();
}

/** Run one model turn, or return the checkpoint already saved for it. */
async function modelTurn(
  deps: PipelineDeps,
  session: SessionDoc,
  key: string,
  role: string,
  system: string,
  user: string,
  options: { maxTokens?: number } = {},
): Promise<string> {
  const saved = session.steps[stepKey(key)];
  if (saved) return saved.text;
  assertNotCancelled(session);
  let reply: AgentReply;
  try {
    reply = await deps.agent({
      role,
      system,
      user,
      maxTokens: options.maxTokens ?? 6000,
      temperature: 0.2,
      cacheKey: `agent-skill-planner:${knowledge.version}:${role}`,
    });
  } catch (error) {
    const name = error instanceof Error ? error.name : "Error";
    if (name === "NimUnavailableError" || name === "NimHttpError") {
      throw new PipelineError("UPSTREAM_UNAVAILABLE", `${role} could not reach the model service (${name})`);
    }
    throw error;
  }
  const record: StepRecord = { key, role, model: reply.model, ms: reply.ms, text: reply.text, createdAt: now(deps).toISOString() };
  await deps.store.saveStep(session.sessionId, record);
  session.steps[stepKey(key)] = record;
  return reply.text;
}

function parseModel<T>(text: string, role: string): T {
  try {
    return parseJsonReply(text) as T;
  } catch {
    throw new PipelineError("BAD_MODEL_OUTPUT", `${role} returned no usable JSON`);
  }
}

function parsesAsJson(text: string): boolean {
  try {
    parseJsonReply(text);
    return true;
  } catch {
    return false;
  }
}

/**
 * A model turn whose reply must be JSON. When the first reply is not parseable, the same role gets one more
 * turn with a stricter instruction. A second failure is left for the caller to report as BAD_MODEL_OUTPUT.
 */
async function jsonTurn(
  deps: PipelineDeps,
  session: SessionDoc,
  key: string,
  role: string,
  system: string,
  user: string,
  options: { maxTokens?: number } = {},
): Promise<string> {
  const first = await modelTurn(deps, session, key, role, system, user, options);
  if (parsesAsJson(first)) return first;
  const retried = await modelTurn(
    deps,
    session,
    `${key}.retry`,
    role,
    system,
    `${user}\n\nYOUR PREVIOUS REPLY WAS NOT A VALID JSON OBJECT. Reply again with only the JSON object in the schema above: no prose, no markdown fences, every brace and bracket closed.`,
    options,
  );
  // Readers look at the canonical key, so it must hold the reply that was accepted, not the unreadable first one.
  const accepted: StepRecord = { ...session.steps[stepKey(`${key}.retry`)]!, key };
  await deps.store.saveStep(session.sessionId, accepted);
  session.steps[stepKey(key)] = accepted;
  return retried;
}

/** Save a deterministic step (no model call) as a checkpoint, unless it already exists. */
async function checkpoint(deps: PipelineDeps, session: SessionDoc, key: string, role: string, text: string): Promise<void> {
  if (session.steps[stepKey(key)]) return;
  const record: StepRecord = { key, role, model: null, ms: 0, text, createdAt: now(deps).toISOString() };
  await deps.store.saveStep(session.sessionId, record);
  session.steps[stepKey(key)] = record;
}

/**
 * The plan for a request that no catalogue skill covers. The honest answer is to say so: answer directly, and
 * list what the request leaves unclear. It is valid under the same validator as any other plan.
 */
export function noSkillPlan(openQuestions: string[]): Record<string, unknown> {
  return {
    mission: { build: ["Answer the request directly. No skill in the catalogue applies to it."] },
    preserve: [],
    prohibit: ["Loading a skill that does not fit the request"],
    loadout: [],
    steps: [
      {
        id: "S1",
        title: "Answer the request directly",
        skills: [],
        dependsOn: [],
        action: "Respond from general knowledge without loading any skill. Ask for any detail the request leaves open.",
        gate: "The response addresses every part of the request as written.",
      },
    ],
    combinations: [],
    rejected: [],
    risks: [],
    verification: ["Read the response against the request and confirm it answers each part."],
    confidence: openQuestions.length ? "medium" : "high",
    openQuestions,
  };
}

async function enter(deps: PipelineDeps, sessionId: string, phase: string, note: string): Promise<void> {
  await deps.store.update(sessionId, { status: "working", phase }, { phase, note });
}

export async function phaseScout(deps: PipelineDeps, sessionId: string): Promise<void> {
  const session = await loadSession(deps, sessionId);
  assertNotCancelled(session);
  await enter(deps, sessionId, "scout", "Scout is shortlisting skills");
  const text = await jsonTurn(
    deps,
    session,
    "scout",
    "scout",
    SCOUT_SYSTEM,
    `CATALOGUE (all skills):\n${catalogText()}\n\nREQUEST:\n${session.request}`,
    { maxTokens: 3000 },
  );
  // Validate what the model proposed; drop anything that is not a real skill.
  const raw = parseModel<{ candidates?: { skill?: unknown }[]; referenceRequests?: unknown[]; unclear?: unknown[] }>(text, "scout");
  const known = new Set(skillNames());
  const candidates = (raw.candidates ?? [])
    .map((c) => (typeof c?.skill === "string" ? c.skill : ""))
    .filter((skill, i, all) => known.has(skill) && all.indexOf(skill) === i)
    .slice(0, MAX_CANDIDATES);
  const refs = (raw.referenceRequests ?? [])
    .filter((r): r is string => typeof r === "string")
    .slice(0, MAX_REFERENCE_REQUESTS);
  const unclear = (raw.unclear ?? [])
    .filter((u): u is string => typeof u === "string" && u.trim().length > 0)
    .slice(0, 6);
  await deps.store.update(sessionId, {}, { phase: "scout", note: `Shortlisted ${candidates.length} skills` });
  session.steps[stepKey("shortlist")] = { key: "shortlist", role: "shortlist", model: null, ms: 0, text: JSON.stringify({ candidates, refs, unclear }), createdAt: now(deps).toISOString() };
  await deps.store.saveStep(sessionId, session.steps[stepKey("shortlist")]);
}

function shortlistOf(session: SessionDoc): { candidates: string[]; refs: string[]; unclear: string[] } {
  const record = session.steps[stepKey("shortlist")];
  if (!record) throw new PipelineError("INTERNAL", "shortlist is missing; scout did not run");
  const parsed = JSON.parse(record.text) as { candidates: string[]; refs: string[]; unclear?: string[] };
  return { candidates: parsed.candidates, refs: parsed.refs, unclear: parsed.unclear ?? [] };
}

export async function phaseBrief(deps: PipelineDeps, sessionId: string): Promise<void> {
  const session = await loadSession(deps, sessionId);
  assertNotCancelled(session);
  const key = "brief";
  if (session.steps[stepKey(key)]) return;
  const { candidates, refs } = shortlistOf(session);
  const brief = packBrief({ skills: candidates, referenceRequests: refs, budgetTokens: BRIEF_BUDGET_TOKENS });
  const record: StepRecord = { key, role: "brief", model: null, ms: 0, text: brief.text, createdAt: now(deps).toISOString() };
  await deps.store.saveStep(sessionId, record);
  await deps.store.update(sessionId, {}, { phase: "brief", note: `Loaded ${brief.included.length} files into the brief${brief.omitted.length ? `, omitted ${brief.omitted.length}` : ""}` });
}

function briefOf(session: SessionDoc): string {
  return session.steps[stepKey("brief")]?.text ?? "";
}

function planFrom(text: string, role: string): Plan {
  return normalisePlan(parseModel(text, role));
}

export async function phaseArchitect(deps: PipelineDeps, sessionId: string, round: number): Promise<void> {
  const session = await loadSession(deps, sessionId);
  assertNotCancelled(session);
  await enter(deps, sessionId, `round-${round}-architect`, `Architect round ${round}`);
  const shortlist = shortlistOf(session);
  if (shortlist.candidates.length === 0) {
    await checkpoint(deps, session, `r${round}.architect`, "architect", JSON.stringify(noSkillPlan(shortlist.unclear)));
    return;
  }
  const brief = briefOf(session);
  if (round === 1) {
    await jsonTurn(deps, session, `r${round}.architect`, "architect", ARCHITECT_SYSTEM, `REQUEST:\n${session.request}\n\nSKILL BRIEF:\n${brief}`, { maxTokens: 9000 });
    return;
  }
  const previousPlan = session.steps[stepKey(`r${round - 1}.architect`)]?.text ?? "";
  const critique = session.steps[stepKey(`r${round - 1}.skeptic`)]?.text ?? "";
  await jsonTurn(
    deps,
    session,
    `r${round}.architect`,
    "architect",
    ARCHITECT_REVISE_SYSTEM,
    `REQUEST:\n${session.request}\n\nSKILL BRIEF:\n${brief}\n\nDRAFT PLAN:\n${previousPlan}\n\nSKEPTIC CRITIQUE:\n${critique}`,
    { maxTokens: 9000 },
  );
}

export async function phaseSkeptic(deps: PipelineDeps, sessionId: string, round: number): Promise<void> {
  const session = await loadSession(deps, sessionId);
  assertNotCancelled(session);
  await enter(deps, sessionId, `round-${round}-skeptic`, `Skeptic round ${round}`);
  if (shortlistOf(session).candidates.length === 0) {
    await checkpoint(deps, session, `r${round}.skeptic`, "skeptic", JSON.stringify({ verdict: "approve", issues: [], missingSkills: [], unnecessarySkills: [] }));
    return;
  }
  const draft = session.steps[stepKey(`r${round}.architect`)]?.text ?? "";
  if (!draft) throw new PipelineError("INTERNAL", `architect round ${round} is missing`);
  const brief = briefOf(session).slice(0, CRITIQUE_CONTEXT_TOKENS * 3);
  await jsonTurn(deps, session, `r${round}.skeptic`, "skeptic", SKEPTIC_SYSTEM, `REQUEST:\n${session.request}\n\nDRAFT PLAN:\n${draft}\n\nSKILL BRIEF (excerpt):\n${brief}`, { maxTokens: 4000 });
}

/**
 * A critique item whose own fix says nothing needs to change is not a problem. Counting those as blockers made
 * approval unreachable, because the critic would contradict itself ("blocker ... no fix needed").
 */
const NO_CHANGE_FIX = /^\s*(no fix|no change|none|not needed|no action|nothing to (fix|change))\b|\bno (fix|change|action) (is )?needed\b|\ball (are|is) (valid|correct)\b|\balready (valid|correct)\b/i;
export function isNoChangeFix(fix: string | undefined): boolean {
  return typeof fix === "string" && NO_CHANGE_FIX.test(fix);
}

/**
 * The blocker and major issues a plan still carries. They go into the plan's open questions when the Skeptic
 * has not approved, so the reader sees what is unresolved rather than only a count.
 */
export function unresolvedIssues(text: string): string[] {
  try {
    const raw = parseJsonReply(text) as { issues?: { severity?: string; area?: string; problem?: string; fix?: string }[] };
    return (Array.isArray(raw.issues) ? raw.issues : [])
      .filter((i) => (i.severity === "blocker" || i.severity === "major") && i.problem && !isNoChangeFix(i.fix))
      .slice(0, 5)
      .map((i) => `Unresolved ${i.severity} (${i.area ?? "plan"}): ${i.problem}${i.fix ? ` Suggested fix: ${i.fix}` : ""}`);
  } catch {
    return [];
  }
}

export function critiqueVerdict(text: string): { approve: boolean; blockers: number; majors: number } {
  // An unreadable critique is never treated as approval; the plan goes out with a recorded open question.
  let raw: { verdict?: string; issues?: { severity?: string; fix?: string }[] };
  try {
    raw = parseJsonReply(text) as typeof raw;
  } catch {
    return { approve: false, blockers: 0, majors: 0 };
  }
  const issues = (Array.isArray(raw.issues) ? raw.issues : []).filter((i) => !isNoChangeFix(i.fix));
  const blockers = issues.filter((i) => i.severity === "blocker").length;
  const majors = issues.filter((i) => i.severity === "major").length;
  // Approval is decided by the issues that remain, not by the verdict word: a "revise" whose only issues are
  // minor, or no-change items, is accepted, so a minor-only critique does not spend another round.
  return { approve: blockers === 0 && majors === 0, blockers, majors };
}

/** Which round's architect plan is the candidate, and whether the critic accepted it. */
export function latestDecision(session: SessionDoc, rounds: number): { round: number; approved: boolean; blockers: number; majors: number } {
  for (let round = rounds; round >= 1; round -= 1) {
    const critique = session.steps[stepKey(`r${round}.skeptic`)];
    if (critique) {
      const verdict = critiqueVerdict(critique.text);
      return { round, approved: verdict.approve, blockers: verdict.blockers, majors: verdict.majors };
    }
  }
  return { round: 0, approved: false, blockers: 0, majors: 0 };
}

export async function phaseRepair(deps: PipelineDeps, sessionId: string, attempt: number, issues: PlanIssue[]): Promise<void> {
  const session = await loadSession(deps, sessionId);
  assertNotCancelled(session);
  await enter(deps, sessionId, `repair-${attempt}`, `Repairing plan (attempt ${attempt})`);
  const current = session.steps[stepKey(`plan.current`)]?.text ?? "";
  const list = issues.map((i) => `- ${i.path}: ${i.message}`).join("\n");
  await jsonTurn(deps, session, `repair${attempt}`, "repair", REPAIR_SYSTEM, `REQUEST:\n${session.request}\n\nSKILL BRIEF:\n${briefOf(session)}\n\nPLAN TO FIX:\n${current}\n\nVALIDATOR FINDINGS (fix exactly these):\n${list}`, { maxTokens: 9000 });
}

export function validatePlanAgainstKnowledge(plan: Plan): PlanIssue[] {
  const knownSkills = new Set(skillNames());
  const knownRefs = new Set<string>();
  for (const skill of knowledge.skills) for (const ref of skill.references) knownRefs.add(`${skill.name}/${ref.path}`);
  return validatePlan(plan, knownSkills, knownRefs);
}

/**
 * Finish the session: take the latest architect plan, repair it while the validator complains,
 * render the A2A plan, and complete the session (and the result cache).
 */
export async function phaseFinish(deps: PipelineDeps, sessionId: string): Promise<void> {
  const session = await loadSession(deps, sessionId);
  assertNotCancelled(session);
  await enter(deps, sessionId, "finish", "Validating and rendering the plan");

  const decision = latestDecision(session, session.maxRounds);
  const architectRound = decision.round || 1;
  let plan = planFrom(session.steps[stepKey(`r${architectRound}.architect`)]?.text ?? "", "architect");

  let issues = validatePlanAgainstKnowledge(plan);
  const repairs: { attempt: number; issuesBefore: number; issuesAfter: number }[] = [];
  for (let attempt = 1; issues.length > 0 && attempt <= MAX_REPAIRS; attempt += 1) {
    const withPlan = await loadSession(deps, sessionId);
    withPlan.steps[stepKey("plan.current")] = { key: "plan.current", role: "plan", model: null, ms: 0, text: JSON.stringify(plan), createdAt: now(deps).toISOString() };
    await deps.store.saveStep(sessionId, withPlan.steps[stepKey("plan.current")]);
    await phaseRepair(deps, sessionId, attempt, issues);
    const after = await loadSession(deps, sessionId);
    const repaired = planFrom(after.steps[stepKey(`repair${attempt}`)]?.text ?? "", "repair");
    const nextIssues = validatePlanAgainstKnowledge(repaired);
    repairs.push({ attempt, issuesBefore: issues.length, issuesAfter: nextIssues.length });
    plan = repaired;
    issues = nextIssues;
  }
  if (issues.length > 0) {
    throw new PipelineError("INVALID_PLAN", `plan still fails validation after ${MAX_REPAIRS} repairs: ${issues.slice(0, 3).map((i) => `${i.path} ${i.message}`).join("; ")}`);
  }

  // Be honest about residual disagreement: the Skeptic's last verdict is recorded, and confidence drops.
  const openQuestions = [...plan.openQuestions];
  if (!decision.approved) {
    openQuestions.push(`The Skeptic still reported ${decision.blockers} blocker(s) and ${decision.majors} major issue(s) after round ${decision.round}; review the trace.`);
    openQuestions.push(...unresolvedIssues(session.steps[stepKey(`r${decision.round}.skeptic`)]?.text ?? ""));
    plan = { ...plan, confidence: decision.blockers > 0 ? "low" : plan.confidence === "high" ? "medium" : plan.confidence };
  }
  plan = { ...plan, openQuestions };

  const planMarkdown = renderA2aPlan(plan, { knowledgeVersion: knowledge.version, sessionId });
  const planJson = JSON.stringify(plan, null, 2);
  const trace = JSON.stringify(
    {
      sessionId,
      knowledgeVersion: knowledge.version,
      maxRounds: session.maxRounds,
      decision,
      repairs,
      steps: Object.values(session.steps)
        .filter((s) => s.role !== "plan")
        .map((s) => ({ key: s.key, role: s.role, model: s.model, ms: s.ms, chars: s.text.length })),
    },
    null,
    2,
  );
  const artifacts = { planMarkdown, planJson, trace };
  const at = now(deps);
  // Cache first: once a task reads as completed, an identical request must already hit the cache. A failed cache
  // write throws here and the step is retried; the cache write is an upsert, so a retry is safe.
  const cacheDoc: CacheDoc = { cacheKey: session.cacheKey, sessionId, plan, artifacts, createdAt: at.toISOString(), expiresAt: cacheExpiryFrom(at) };
  await deps.store.putCache(cacheDoc);
  await deps.store.update(
    sessionId,
    { status: "completed", phase: "done", plan, artifacts, error: null },
    { phase: "done", note: "Plan complete" },
  );
}

/** Record a failure with a code the caller can act on. */
export async function recordFailure(deps: PipelineDeps, sessionId: string, code: string, message: string): Promise<void> {
  await deps.store.update(sessionId, { status: "failed", error: { code, message: message.slice(0, 400) } }, { phase: "failed", note: `Failed: ${code}` });
}

export async function failSession(deps: PipelineDeps, sessionId: string, error: unknown): Promise<void> {
  const code = error instanceof PipelineError ? error.code : "INTERNAL";
  const message = error instanceof Error ? error.message : "unknown error";
  await recordFailure(deps, sessionId, code, message);
}

/** Workflow steps lose error classes when they cross the durable boundary, so codes travel as "[CODE] message". */
export function encodeFailure(error: unknown): Error {
  const code = error instanceof PipelineError ? error.code : "INTERNAL";
  const message = error instanceof Error ? error.message : String(error);
  return new Error(`[${code}] ${message}`);
}

export function decodeFailure(text: string): { code: string; message: string } {
  const match = /^\[([A-Z_]+)\]\s*([\s\S]*)$/.exec(text);
  return match ? { code: match[1], message: match[2] } : { code: "INTERNAL", message: text };
}

export async function cancelSession(deps: PipelineDeps, sessionId: string): Promise<void> {
  await deps.store.update(sessionId, { cancelRequested: true, status: "canceled", phase: "canceled" }, { phase: "canceled", note: "Cancelled by caller" });
}

