import { knowledge } from "@/lib/knowledge";
import { loadNimKeys } from "@/lib/nim/keys";
import { NIM_MODELS } from "@/lib/nim/models";
import { configuredDigests } from "@/lib/auth";

// Reports configuration shape only. No key, token, URI or secret value is ever returned.
export const dynamic = "force-dynamic";

export function GET() {
  return Response.json({
    status: "ok",
    knowledgeVersion: knowledge.version,
    skills: knowledge.skillCount,
    nimKeysConfigured: loadNimKeys(process.env).length,
    nimModels: NIM_MODELS,
    clientTokensConfigured: configuredDigests(process.env).length,
    mongoConfigured: Boolean(process.env.MONGODB_URI),
    protocol: { a2a: "1.0", binding: "JSONRPC", agentCard: "/.well-known/agent-card.json", endpoint: "/a2a" },
  });
}
