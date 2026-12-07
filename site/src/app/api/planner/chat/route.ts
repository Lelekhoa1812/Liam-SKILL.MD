import { PLANNER_URL, readBody, relay, tooLarge, upstreamHeaders } from "@/lib/planner";

export const runtime = "nodejs";
export const maxDuration = 300;

/** One planner chat turn, relayed to the planner. The reply streams back as plain text. */
export async function POST(request: Request): Promise<Response> {
  const body = await readBody(request);
  if (body === null) return tooLarge();
  const upstream = await fetch(`${PLANNER_URL}/api/chat`, {
    method: "POST",
    headers: upstreamHeaders(request),
    body,
    cache: "no-store",
    signal: AbortSignal.timeout(280_000),
  });
  return relay(upstream);
}
