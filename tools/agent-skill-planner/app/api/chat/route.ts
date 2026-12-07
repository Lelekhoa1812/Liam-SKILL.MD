import { CHAT_LIMIT, consume, limitStore } from "../../../lib/chat/limit";
import { clientIp, visitorFrom } from "../../../lib/chat/identity";
import { chatMessages, cleanTurns, TurnError } from "../../../lib/chat/prompt";
import { streamChat } from "../../../lib/chat/stream";
import { getNimPool } from "../../../lib/nim/provider";

export const runtime = "nodejs";
export const maxDuration = 300;

/** One planner chat turn. The reply streams back as plain text; the browser owns the conversation. */
export async function POST(request: Request): Promise<Response> {
  const visitor = visitorFrom(request);
  const headers: Record<string, string> = visitor.setCookie ? { "set-cookie": visitor.setCookie } : {};
  if (getNimPool(process.env).size === 0) {
    return reply({ error: "The chat is not configured on this deployment." }, 503, headers);
  }
  let turns;
  try {
    const body = (await request.json()) as { messages?: unknown };
    turns = cleanTurns(body.messages);
  } catch (error) {
    const message = error instanceof TurnError ? error.message : "Send the messages as JSON.";
    return reply({ error: message }, 400, headers);
  }
  const decision = await consume(limitStore(), clientIp(request), CHAT_LIMIT);
  if (!decision.allowed) {
    return reply({ error: "You have sent many messages this hour. Try again later." }, 429, { ...headers, "retry-after": String(decision.retryAfterSec) });
  }

  const encoder = new TextEncoder();
  const stream = new ReadableStream<Uint8Array>({
    async start(controller) {
      const write = (text: string) => {
        try {
          controller.enqueue(encoder.encode(text));
        } catch {
          // The visitor left, so there is nowhere to write.
        }
      };
      try {
        await streamChat(chatMessages(turns), write, { signal: request.signal });
      } catch (error) {
        console.error(`Planner chat failed: ${error instanceof Error ? error.name : "Error"}`);
        write("\n\nThe assistant could not reply just now. Try again in a moment.");
      } finally {
        try {
          controller.close();
        } catch {
          // Already closed.
        }
      }
    },
  });
  return new Response(stream, {
    headers: {
      "content-type": "text/plain; charset=utf-8",
      "cache-control": "no-store",
      "x-content-type-options": "nosniff",
      ...headers,
    },
  });
}

function reply(body: unknown, status: number, headers: Record<string, string>): Response {
  return Response.json(body, { status, headers: { "cache-control": "no-store", ...headers } });
}
