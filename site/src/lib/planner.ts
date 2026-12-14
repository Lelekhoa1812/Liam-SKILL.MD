// Server-side settings for the planner chat proxy. The planner keeps its own visitor cookie, rate limits and tasks;
// this site only relays requests to it, so no planner token ever reaches the browser.

export const PLANNER_URL = (process.env.PLANNER_URL ?? "https://agent-skill-planner-drab.vercel.app").replace(/\/$/, "");

const MAX_BODY_BYTES = 64 * 1024;

/** Headers the planner needs from the visitor: the visitor cookie and the client address for rate limiting. */
export function upstreamHeaders(request: Request): Record<string, string> {
  const headers: Record<string, string> = { "content-type": "application/json" };
  const cookie = request.headers.get("cookie");
  if (cookie) headers.cookie = cookie;
  const forwarded = request.headers.get("x-forwarded-for");
  if (forwarded) headers["x-forwarded-for"] = forwarded;
  return headers;
}

/** Relays the planner's answer to the browser, including the visitor cookie it sets. */
export function relay(upstream: Response): Response {
  const headers = new Headers();
  for (const name of ["content-type", "cache-control", "retry-after"]) {
    const value = upstream.headers.get(name);
    if (value) headers.set(name, value);
  }
  for (const cookie of upstream.headers.getSetCookie()) headers.append("set-cookie", cookie);
  return new Response(upstream.body, { status: upstream.status, headers });
}

/** Reads a request body, refusing anything larger than the chat or plan forms can produce. */
export async function readBody(request: Request): Promise<string | null> {
  const text = await request.text();
  return new TextEncoder().encode(text).byteLength > MAX_BODY_BYTES ? null : text;
}

export function tooLarge(): Response {
  return Response.json({ error: "That message is too large. Shorten it and try again." }, { status: 413, headers: { "cache-control": "no-store" } });
}
