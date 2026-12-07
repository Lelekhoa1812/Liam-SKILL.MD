import { PLANNER_URL, readBody, relay, tooLarge, upstreamHeaders } from "@/lib/planner";

export const runtime = "nodejs";
export const maxDuration = 60;

/** Sends the visitor's confirmed request to the planner, which returns at once with a task id. */
export async function POST(request: Request): Promise<Response> {
  const body = await readBody(request);
  if (body === null) return tooLarge();
  const upstream = await fetch(`${PLANNER_URL}/api/chat/plan`, {
    method: "POST",
    headers: upstreamHeaders(request),
    body,
    cache: "no-store",
    signal: AbortSignal.timeout(55_000),
  });
  return relay(upstream);
}

/** Reads one of this visitor's planning tasks. Only the id is forwarded. */
export async function GET(request: Request): Promise<Response> {
  const id = new URL(request.url).searchParams.get("id") ?? "";
  const upstream = await fetch(`${PLANNER_URL}/api/chat/plan?id=${encodeURIComponent(id)}`, {
    headers: upstreamHeaders(request),
    cache: "no-store",
    signal: AbortSignal.timeout(55_000),
  });
  return relay(upstream);
}
