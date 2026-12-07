import { NIM_CALL_TIMEOUT_MS, NimHttpError, NimUnavailableError, nimChatUrl } from "../nim/agent";
import { NIM_MODELS } from "../nim/models";
import type { NimPool } from "../nim/pool";
import { createPoolFetch, getNimPool } from "../nim/provider";
import { readDeltas } from "../nim/stream";

export type ChatMessage = { role: string; content: string };

export type StreamOptions = {
  signal?: AbortSignal;
  pool?: NimPool;
  fetchImpl?: typeof fetch;
  models?: readonly string[];
  url?: string;
};

/** One chat reply, streamed. Each text delta goes to onDelta as it arrives; the full reply is returned at the end. */
export async function streamChat(
  messages: readonly ChatMessage[],
  onDelta: (text: string) => void,
  options: StreamOptions = {},
): Promise<{ text: string; model: string }> {
  const models = options.models ?? NIM_MODELS;
  const pool = options.pool ?? getNimPool(process.env);
  if (pool.size === 0) throw new NimUnavailableError("No NVIDIA NIM key is configured");
  const fetchImpl = options.fetchImpl ?? createPoolFetch(pool, models);
  const timeout = AbortSignal.timeout(NIM_CALL_TIMEOUT_MS);
  const signal = options.signal ? AbortSignal.any([options.signal, timeout]) : timeout;
  const response = await fetchImpl(options.url ?? nimChatUrl(), {
    method: "POST",
    body: JSON.stringify({ model: models[0], messages, temperature: 0.4, max_tokens: 700 }),
    signal,
  });
  if (!response.ok) {
    await response.body?.cancel().catch(() => undefined);
    throw new NimHttpError(response.status, `NIM returned HTTP ${response.status} for the planner chat`);
  }
  const { text } = await readDeltas(response, onDelta, signal);
  if (!text.trim()) throw new NimHttpError(502, "NIM returned an empty chat reply");
  return { text, model: models[0] };
}
