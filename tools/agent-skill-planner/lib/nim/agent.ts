import { NIM_CHAT_URL, NIM_MODELS } from "./models";
import type { NimPool } from "./pool";
import { createPoolFetch, getNimPool } from "./provider";
import { readDeltas } from "./stream";

export class NimUnavailableError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "NimUnavailableError";
  }
}

export class NimHttpError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
    this.name = "NimHttpError";
  }
}

export type AgentCall = {
  /** Role name, for logs and traces only (for example "scout", "architect", "skeptic"). */
  role: string;
  system: string;
  user: string;
  maxTokens?: number;
  temperature?: number;
  /** Stable prefix key. Calls that share a system prompt and catalogue reuse NIM's prompt cache. */
  cacheKey: string;
  signal?: AbortSignal;
};

export type AgentReply = { text: string; model: string; finish: string | null; ms: number };

export type AgentDeps = {
  pool?: NimPool;
  fetchImpl?: typeof fetch;
  models?: readonly string[];
  url?: string;
};

/** One NIM call may stream a long plan, but it must not hold a workflow step open indefinitely. */
export const NIM_CALL_TIMEOUT_MS = 240_000;

export function nimChatUrl(): string {
  return process.env.NVIDIA_NIM_CHAT_URL?.trim() || NIM_CHAT_URL;
}

/**
 * One planning turn. The request goes through the profile's key pool (rotation, pacing, cooldowns,
 * model fallback), and the reply is read from the SSE stream as plain text.
 */
export async function callAgent(call: AgentCall, deps: AgentDeps = {}): Promise<AgentReply> {
  const models = deps.models ?? NIM_MODELS;
  const pool = deps.pool ?? getNimPool(process.env);
  if (pool.size === 0) throw new NimUnavailableError("No NVIDIA NIM key is configured");
  const fetchImpl = createPoolFetch(pool, models);
  const body = {
    model: models[0],
    messages: [
      { role: "system", content: call.system },
      { role: "user", content: call.user },
    ],
    temperature: call.temperature ?? 0.2,
    max_tokens: call.maxTokens ?? 6000,
    prompt_cache_key: call.cacheKey,
  };
  const started = Date.now();
  const timeout = AbortSignal.timeout(NIM_CALL_TIMEOUT_MS);
  const signal = call.signal ? AbortSignal.any([call.signal, timeout]) : timeout;
  const response = await (deps.fetchImpl ?? fetchImpl)(deps.url ?? nimChatUrl(), {
    method: "POST",
    body: JSON.stringify(body),
    signal,
  });
  if (!response.ok) {
    await response.body?.cancel().catch(() => undefined);
    throw new NimHttpError(response.status, `NIM returned HTTP ${response.status} for role ${call.role}`);
  }
  const { text, finish } = await readDeltas(response, () => undefined, signal);
  if (!text.trim()) throw new NimHttpError(502, `NIM returned an empty reply for role ${call.role}`);
  return { text, model: models[0], finish, ms: Date.now() - started };
}
