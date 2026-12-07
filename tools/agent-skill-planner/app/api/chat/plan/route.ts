import { callerFor, clientIp, visitorFrom } from "../../../../lib/chat/identity";
import { PLAN_LIMIT, consume, limitStore } from "../../../../lib/chat/limit";
import { PlanError, readPlan, submitPlan } from "../../../../lib/chat/plan";
import { plannerContext } from "../../../../lib/context";
import { getNimPool } from "../../../../lib/nim/provider";

export const runtime = "nodejs";
export const maxDuration = 60;


/** Sends the visitor's confirmed request to the planner. The browser never sees a planner token. */
export async function POST(request: Request): Promise<Response> {
  const visitor = visitorFrom(request);
  const headers: Record<string, string> = visitor.setCookie ? { "set-cookie": visitor.setCookie } : {};
  if (getNimPool(process.env).size === 0) {
    return reply({ error: "The planner is not configured on this deployment." }, 503, headers);
  }
  let task: unknown;
  try {
    task = ((await request.json()) as { task?: unknown }).task;
  } catch {
    return reply({ error: "Send the request as JSON." }, 400, headers);
  }
  if (typeof task !== "string") return reply({ error: "Send the request as a text field named task." }, 400, headers);
  const decision = await consume(limitStore(), clientIp(request), PLAN_LIMIT);
  if (!decision.allowed) {
    return reply({ error: "You have started the daily allowance of plans. Try again tomorrow." }, 429, { ...headers, "retry-after": String(decision.retryAfterSec) });
  }
  try {
    const view = await submitPlan(task, plannerContext(callerFor(visitor.id)));
    return reply(view, 202, headers);
  } catch (error) {
    return planFailure(error, headers);
  }
}

/** Reads a task this visitor owns. Polling is free: only starting a plan counts against the allowance. */
export async function GET(request: Request): Promise<Response> {
  const visitor = visitorFrom(request);
  const headers: Record<string, string> = visitor.setCookie ? { "set-cookie": visitor.setCookie } : {};
  const id = new URL(request.url).searchParams.get("id") ?? "";
  try {
    return reply(await readPlan(id, plannerContext(callerFor(visitor.id))), 200, headers);
  } catch (error) {
    return planFailure(error, headers);
  }
}

function planFailure(error: unknown, headers: Record<string, string>): Response {
  if (error instanceof PlanError) return reply({ error: error.message }, error.status, headers);
  console.error(`Planner request failed: ${error instanceof Error ? error.name : "Error"}`);
  return reply({ error: "The planner could not be reached. Try again in a moment." }, 502, headers);
}

function reply(body: unknown, status: number, headers: Record<string, string>): Response {
  return Response.json(body, { status, headers: { "cache-control": "no-store", ...headers } });
}
