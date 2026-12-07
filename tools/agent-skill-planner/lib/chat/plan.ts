import { handleJsonRpc, type A2AContext } from "../a2a";
import { estimateTokens, MAX_REQUEST_TOKENS } from "../tokens";

export type PlanView = {
  taskId: string;
  state: string;
  phase: string | null;
  plan: string | null;
  confidence: string | null;
  openQuestions: string[];
  error: string | null;
};

export class PlanError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
    this.name = "PlanError";
  }
}

const TASK_ID = /^[A-Za-z0-9-]{8,64}$/;

/** Starts a planning task for one visitor. It returns at once, and the browser polls readPlan. */
export async function submitPlan(task: string, ctx: A2AContext): Promise<PlanView> {
  const text = task.trim();
  if (!text) throw new PlanError(400, "Write the request before sending it to the planner.");
  if (estimateTokens(text) > MAX_REQUEST_TOKENS) {
    throw new PlanError(413, `The request is over the ${MAX_REQUEST_TOKENS.toLocaleString()} token limit. Shorten it or split it.`);
  }
  const result = await rpc(ctx, "SendMessage", {
    message: { role: "ROLE_USER", parts: [{ text }] },
    configuration: { returnImmediately: true, maxRounds: 2 },
  });
  return summarise((result.task ?? result) as Record<string, unknown>);
}

export async function readPlan(taskId: string, ctx: A2AContext): Promise<PlanView> {
  if (!TASK_ID.test(taskId)) throw new PlanError(404, "No planning task has that id for this visitor.");
  const task = await rpc(ctx, "GetTask", { id: taskId });
  return summarise(task);
}

async function rpc(ctx: A2AContext, method: string, params: Record<string, unknown>): Promise<Record<string, unknown>> {
  const request = new Request("https://planner.internal/a2a", {
    method: "POST",
    headers: { "content-type": "application/json", "A2A-Version": "1.0" },
    body: JSON.stringify({ jsonrpc: "2.0", id: crypto.randomUUID(), method, params }),
  });
  const response = await handleJsonRpc(request, ctx);
  const payload = (await response.json()) as {
    result?: Record<string, unknown>;
    error?: { message?: string; data?: { reason?: string }[] };
  };
  if (payload.error) {
    const reason = payload.error.data?.find((item) => item.reason)?.reason;
    if (reason === "TASK_NOT_FOUND") throw new PlanError(404, "No planning task has that id for this visitor.");
    throw new PlanError(422, payload.error.message ?? "The planner refused the request.");
  }
  return payload.result ?? {};
}

function summarise(task: Record<string, unknown>): PlanView {
  const status = (task.status ?? {}) as { state?: string; message?: { parts?: { text?: string }[] } };
  const state = status.state ?? "TASK_STATE_UNKNOWN";
  const metadata = (task.metadata ?? {}) as { phase?: string };
  const artifacts = (task.artifacts ?? []) as { name?: string; parts?: { text?: string; data?: unknown }[] }[];
  const markdown = artifacts.find((item) => item.name === "agent-skill-plan.md")?.parts?.find((part) => typeof part.text === "string")?.text ?? null;
  const json = artifacts.find((item) => item.name === "agent-skill-plan.json")?.parts?.find((part) => part.data !== undefined)?.data as
    | { confidence?: unknown; openQuestions?: unknown }
    | undefined;
  return {
    taskId: String(task.id ?? ""),
    state,
    phase: typeof metadata.phase === "string" ? metadata.phase : null,
    plan: state === "TASK_STATE_COMPLETED" ? markdown : null,
    confidence: typeof json?.confidence === "string" ? json.confidence : null,
    openQuestions: Array.isArray(json?.openQuestions) ? json.openQuestions.filter((item): item is string => typeof item === "string") : [],
    error: state === "TASK_STATE_FAILED" ? status.message?.parts?.[0]?.text ?? "The planner could not finish this request." : null,
  };
}
