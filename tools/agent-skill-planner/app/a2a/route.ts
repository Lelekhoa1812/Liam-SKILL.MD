import { authenticate } from "@/lib/auth";
import { handleJsonRpc } from "@/lib/a2a";
import { plannerContext } from "@/lib/context";

export const runtime = "nodejs";
export const maxDuration = 300;

export async function POST(request: Request): Promise<Response> {
  const caller = authenticate(request.headers.get("authorization"));
  if (!caller) {
    return Response.json(
      { jsonrpc: "2.0", id: null, error: { code: -32001, message: "authentication required", data: [{ "@type": "type.googleapis.com/google.rpc.ErrorInfo", reason: "UNAUTHENTICATED", domain: "a2a-protocol.org" }] } },
      { status: 401, headers: { "WWW-Authenticate": 'Bearer realm="agent-skill-planner"' } },
    );
  }
  return handleJsonRpc(request, plannerContext(caller));
}

export function GET(): Response {
  return Response.json({
    service: "Agent Skill Planner",
    protocol: "A2A 1.0 (JSON-RPC over HTTP)",
    agentCard: "/.well-known/agent-card.json",
    howToCall: "POST this endpoint with a bearer token and a JSON-RPC SendMessage request.",
  });
}
