import { callAgent, type AgentCall, type AgentReply } from "./nim/agent";
import type { PipelineDeps } from "./planner/pipeline";
import { MongoSessionStore, type SessionStore } from "./store";

// Production wiring: one MongoDB session store (shared connection with the profile app) and the NIM key pool.
// Tests replace these through setPipelineDeps, so the same pipeline runs against memory and a fake model.

let store: SessionStore | undefined;
let overrides: Partial<PipelineDeps> | undefined;

function defaultStore(): SessionStore {
  if (!store) store = new MongoSessionStore();
  return store;
}

export function pipelineDeps(): PipelineDeps {
  return {
    store: overrides?.store ?? defaultStore(),
    agent: overrides?.agent ?? ((call: AgentCall): Promise<AgentReply> => callAgent(call)),
    now: overrides?.now,
  };
}

/** For tests only. Pass undefined to restore production wiring. */
export function setPipelineDeps(next: Partial<PipelineDeps> | undefined): void {
  overrides = next;
}
