import { agentCard } from "@/lib/a2a";

// Dynamic on purpose: the card advertises the origin it was served from, so it must be read per request.
export const dynamic = "force-dynamic";

export function GET(request: Request) {
  const origin = new URL(request.url).origin;
  return Response.json(agentCard(origin), {
    headers: { "cache-control": "public, max-age=300", "access-control-allow-origin": "*" },
  });
}
