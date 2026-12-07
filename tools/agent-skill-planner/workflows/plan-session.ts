// The durable planning session. Each step is a checkpointed unit: if the process dies, the run resumes
// at the first step without a saved result, and every finished model call is reused rather than repeated.
//
// Errors that cross a step boundary lose their class, so steps return plain outcomes and carry error
// codes as "[CODE] message" (see encodeFailure). FatalError stops retries for requests that cannot succeed.

import { FatalError } from "workflow";
import { pipelineDeps } from "../lib/deps";
import {
  CancelledError,
  decodeFailure,
  encodeFailure,
  latestDecision,
  loadSession,
  phaseArchitect,
  phaseBrief,
  phaseFinish,
  phaseScout,
  phaseSkeptic,
  recordFailure,
  PipelineError,
  type PipelineDeps,
} from "../lib/planner/pipeline";

const NEVER_RETRY = new Set(["NOT_FOUND", "INVALID_REQUEST", "REQUEST_TOO_LARGE", "INVALID_PLAN"]);

async function guarded(work: (deps: PipelineDeps) => Promise<void>): Promise<"ok" | "cancelled"> {
  try {
    await work(pipelineDeps());
    return "ok";
  } catch (error) {
    if (error instanceof CancelledError) return "cancelled";
    if (error instanceof PipelineError && NEVER_RETRY.has(error.code)) throw new FatalError(encodeFailure(error).message);
    throw encodeFailure(error); // retryable by the runtime: upstream outages and malformed model output
  }
}

async function stepStart(sessionId: string): Promise<{ maxRounds: number; cancelled: boolean }> {
  "use step";
  const deps = pipelineDeps();
  const session = await loadSession(deps, sessionId);
  if (session.cancelRequested) return { maxRounds: session.maxRounds, cancelled: true };
  await deps.store.update(sessionId, { status: "working", phase: "start" }, { phase: "start", note: "Planning session started" });
  return { maxRounds: session.maxRounds, cancelled: false };
}

async function stepScout(sessionId: string): Promise<"ok" | "cancelled"> {
  "use step";
  return guarded((deps) => phaseScout(deps, sessionId));
}

async function stepBrief(sessionId: string): Promise<"ok" | "cancelled"> {
  "use step";
  return guarded((deps) => phaseBrief(deps, sessionId));
}

async function stepArchitect(sessionId: string, round: number): Promise<"ok" | "cancelled"> {
  "use step";
  return guarded((deps) => phaseArchitect(deps, sessionId, round));
}

async function stepSkeptic(sessionId: string, round: number): Promise<"ok" | "cancelled"> {
  "use step";
  return guarded((deps) => phaseSkeptic(deps, sessionId, round));
}

async function stepApproved(sessionId: string, round: number): Promise<boolean> {
  "use step";
  const deps = pipelineDeps();
  const session = await loadSession(deps, sessionId);
  return latestDecision(session, round).approved;
}

async function stepFinish(sessionId: string): Promise<"ok" | "cancelled"> {
  "use step";
  return guarded((deps) => phaseFinish(deps, sessionId));
}

async function stepRecordFailure(sessionId: string, text: string): Promise<void> {
  "use step";
  const { code, message } = decodeFailure(text);
  await recordFailure(pipelineDeps(), sessionId, code, message);
}

export type PlanSessionResult = { sessionId: string; status: "completed" | "failed" | "canceled" };

export async function planSessionWorkflow(sessionId: string): Promise<PlanSessionResult> {
  "use workflow";
  try {
    const start = await stepStart(sessionId);
    if (start.cancelled) return { sessionId, status: "canceled" };
    if ((await stepScout(sessionId)) === "cancelled") return { sessionId, status: "canceled" };
    if ((await stepBrief(sessionId)) === "cancelled") return { sessionId, status: "canceled" };
    for (let round = 1; round <= start.maxRounds; round += 1) {
      if ((await stepArchitect(sessionId, round)) === "cancelled") return { sessionId, status: "canceled" };
      if ((await stepSkeptic(sessionId, round)) === "cancelled") return { sessionId, status: "canceled" };
      if (await stepApproved(sessionId, round)) break;
    }
    if ((await stepFinish(sessionId)) === "cancelled") return { sessionId, status: "canceled" };
    return { sessionId, status: "completed" };
  } catch (error) {
    const text = error instanceof Error ? error.message : String(error);
    await stepRecordFailure(sessionId, text);
    return { sessionId, status: "failed" };
  }
}
