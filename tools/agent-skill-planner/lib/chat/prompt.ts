// Pure helpers shared by the server routes and the browser component: no Node APIs in this file.

export const READY_MARKER = "[[READY]]";
export const MAX_TURNS = 10;
export const MAX_TURN_CHARS = 2000;

export type ChatTurn = { role: "user" | "assistant"; text: string };

export class TurnError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "TurnError";
  }
}

export const CHAT_SYSTEM = [
  "PLANNER CHAT. You help a visitor write one complete request for the Agent Skill Planner.",
  "The planner reads a library of agent skills and returns a plan: which skills to load, when to load each one, and a gate for every step. You do not write that plan.",
  "Ask for what the planner needs: the goal, the constraints, the repository or context, the files involved, and what done looks like. Ask at most two questions in one reply.",
  "Keep replies short and plain. Do not invent skills, file names or facts the visitor did not give you.",
  `When the request is complete and the visitor has confirmed the goal and what done looks like, reply with one short sentence saying it is ready, then the marker ${READY_MARKER} on its own line, then the full request text the planner should receive.`,
  "Never use the marker before that confirmation.",
].join("\n");

/** Validates the browser's messages. The last one must be the visitor's, and only the most recent turns are kept. */
export function cleanTurns(input: unknown): ChatTurn[] {
  if (!Array.isArray(input) || input.length === 0) throw new TurnError("Send at least one message.");
  const turns = input.map((item): ChatTurn => {
    if (!item || typeof item !== "object") throw new TurnError("Each message must be an object.");
    const { role, text } = item as { role?: unknown; text?: unknown };
    if (role !== "user" && role !== "assistant") throw new TurnError("Each message needs a role of user or assistant.");
    if (typeof text !== "string") throw new TurnError("Each message needs text.");
    const trimmed = text.trim();
    if (!trimmed) throw new TurnError("Messages cannot be empty.");
    if (trimmed.length > MAX_TURN_CHARS) throw new TurnError(`Each message is limited to ${MAX_TURN_CHARS} characters.`);
    return { role, text: trimmed };
  });
  if (turns[turns.length - 1].role !== "user") throw new TurnError("The last message must be the visitor's.");
  return turns.slice(-MAX_TURNS);
}

export function chatMessages(turns: readonly ChatTurn[]): { role: string; content: string }[] {
  return [{ role: "system", content: CHAT_SYSTEM }, ...turns.map((turn) => ({ role: turn.role, content: turn.text }))];
}

/** The request text after the marker, or null when the assistant has not declared the request ready. */
export function readyTask(reply: string): string | null {
  const index = reply.indexOf(READY_MARKER);
  if (index === -1) return null;
  const task = reply.slice(index + READY_MARKER.length).trim();
  return task.length > 0 ? task : null;
}
