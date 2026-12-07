import { start } from "workflow/api";
import type { A2AContext } from "./a2a";
import type { Caller } from "./auth";
import { pipelineDeps } from "./deps";
import { planSessionWorkflow } from "../workflows/plan-session";

/** The A2A context for one caller. The public endpoint and the in-app chat both use this wiring. */
export function plannerContext(caller: Caller): A2AContext {
  return {
    caller,
    deps: pipelineDeps(),
    startRun: async (sessionId) => {
      const run = await start(planSessionWorkflow, [sessionId]);
      return run.runId;
    },
  };
}
