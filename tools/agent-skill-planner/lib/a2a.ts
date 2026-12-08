// Agent2Agent (A2A) protocol 1.0, JSON-RPC binding. Method names, enum values and error codes follow the
// normative a2a.proto at v1.0.1 (github.com/a2aproject/A2A/specification/a2a.proto).

import { randomUUID } from "node:crypto";
import { knowledge } from "./knowledge";
import { type Caller, digest } from "./auth";
import { ARCHITECT_REVISE_SYSTEM, ARCHITECT_SYSTEM, REPAIR_SYSTEM, SCOUT_SYSTEM, SKEPTIC_SYSTEM } from "./agents/prompts";
import { PLANNER_BEHAVIOUR_VERSION } from "./plan";
import { MAX_REQUEST_TOKENS } from "./tokens";
import { cancelSession, PipelineError, validateRequest, type PipelineDeps } from "./planner/pipeline";
import { type SessionDoc, type TaskStatus, expiryFrom, SESSION_TTL_DAYS, StoreUnavailableError } from "./store";

export const A2A_VERSION = "1.0";
export const MAX_ROUNDS_DEFAULT = 2;
export const MAX_ROUNDS_LIMIT = 3;
export const BLOCKING_WAIT_MS = 45_000;
export const POLL_MS = 1_000;

// Standard JSON-RPC codes and A2A-specific codes (spec section 5.4).
export const ERR = {
  parse: -32700,
  invalidRequest: -32600,
  methodNotFound: -32601,
  invalidParams: -32602,
  internal: -32603,
  taskNotFound: -32001,
  taskNotCancelable: -32002,
  unsupportedOperation: -32004,
  contentType: -32005,
  versionNotSupported: -32009,
} as const;

const TERMINAL: readonly TaskStatus[] = ["completed", "failed", "canceled"];
const STATE: Record<TaskStatus, string> = {
  submitted: "TASK_STATE_SUBMITTED",
  working: "TASK_STATE_WORKING",
  completed: "TASK_STATE_COMPLETED",
  failed: "TASK_STATE_FAILED",
  canceled: "TASK_STATE_CANCELED",
};

export type A2AContext = {
  caller: Caller;
  deps: PipelineDeps;
  /** Starts the durable workflow for a session and returns its run id (or null when none is used). */
  startRun: (sessionId: string) => Promise<string | null>;
  blockingWaitMs?: number;
  pollMs?: number;
  now?: () => Date;
};

type JsonRpcId = string | number | null;

function rpcResult(id: JsonRpcId, result: unknown): Response {
  return Response.json({ jsonrpc: "2.0", id, result }, { headers: { "A2A-Version": A2A_VERSION } });
}

function rpcError(id: JsonRpcId, code: number, message: string, reason?: string, status = 200): Response {
  const error: Record<string, unknown> = { code, message };
  if (reason) error.data = [{ "@type": "type.googleapis.com/google.rpc.ErrorInfo", reason, domain: "a2a-protocol.org" }];
  return Response.json({ jsonrpc: "2.0", id, error }, { status, headers: { "A2A-Version": A2A_VERSION } });
}

function isTerminal(status: TaskStatus): boolean {
  return TERMINAL.includes(status);
}

/** Map a stored session to an A2A Task (spec 4.1.1). */
export function taskOf(session: SessionDoc): Record<string, unknown> {
  const at = new Date().toISOString();
  const statusMessage =
    session.status === "failed"
      ? { messageId: `${session.sessionId}-error`, role: "ROLE_AGENT", taskId: session.sessionId, contextId: session.contextId, parts: [{ text: `${session.error?.code ?? "FAILED"}: ${session.error?.message ?? ""}` }] }
      : session.status === "completed"
        ? { messageId: `${session.sessionId}-done`, role: "ROLE_AGENT", taskId: session.sessionId, contextId: session.contextId, parts: [{ text: "Plan complete. See the artifacts." }] }
        : { messageId: `${session.sessionId}-${session.phase}`, role: "ROLE_AGENT", taskId: session.sessionId, contextId: session.contextId, parts: [{ text: session.phase }] };
  const artifacts = session.status === "completed" && session.artifacts ? artifactsOf(session) : [];
  return {
    id: session.sessionId,
    contextId: session.contextId,
    status: { state: STATE[session.status], message: statusMessage, timestamp: session.updatedAt || at },
    artifacts,
    history: [],
    metadata: {
      phase: session.phase,
      knowledgeVersion: session.knowledgeVersion,
      cacheHit: session.cacheHit,
      maxRounds: session.maxRounds,
      runId: session.runId,
    },
  };
}

export function artifactsOf(session: SessionDoc): Record<string, unknown>[] {
  const artifacts = session.artifacts;
  if (!artifacts) return [];
  return [
    {
      artifactId: `${session.sessionId}-plan-md`,
      name: "agent-skill-plan.md",
      description: "The plan in the A2A plan format: mission, load order, steps, gates and verification.",
      parts: [{ text: artifacts.planMarkdown, mediaType: "text/markdown" }],
    },
    {
      artifactId: `${session.sessionId}-plan-json`,
      name: "agent-skill-plan.json",
      description: "The same plan as structured data, validated against the skill catalogue.",
      parts: [{ data: JSON.parse(artifacts.planJson), mediaType: "application/json" }],
    },
    {
      artifactId: `${session.sessionId}-trace`,
      name: "trace.json",
      description: "Which agent role ran, on which model, how long it took, and the review decisions.",
      parts: [{ data: JSON.parse(artifacts.trace), mediaType: "application/json" }],
    },
  ];
}

/** Turn an incoming A2A message into the request text and round budget. */
export function readMessage(params: unknown): { request: string; maxRounds: number; contextId: string | null } {
  const p = (params ?? {}) as Record<string, unknown>;
  const message = p.message as Record<string, unknown> | undefined;
  if (!message || typeof message !== "object") throw new RpcError(ERR.invalidParams, "params.message is required");
  const role = message.role;
  if (role !== undefined && role !== "ROLE_USER" && role !== "user") {
    throw new RpcError(ERR.invalidParams, "message.role must be ROLE_USER");
  }
  const parts = Array.isArray(message.parts) ? (message.parts as Record<string, unknown>[]) : [];
  if (parts.length === 0) throw new RpcError(ERR.invalidParams, "message.parts must not be empty");
  const chunks: string[] = [];
  for (const part of parts) {
    if (typeof part.text === "string") {
      chunks.push(part.text);
    } else if (part.data && typeof part.data === "object") {
      const data = part.data as Record<string, unknown>;
      chunks.push(typeof data.request === "string" ? data.request : JSON.stringify(part.data));
    } else {
      throw new RpcError(ERR.contentType, "only text and data parts are supported; files and URLs are not");
    }
  }
  const request = chunks.join("\n\n").trim();
  const metadata = (message.metadata ?? {}) as Record<string, unknown>;
  const requested = Number((p.configuration as Record<string, unknown> | undefined)?.maxRounds ?? metadata.maxRounds ?? MAX_ROUNDS_DEFAULT);
  const maxRounds = Number.isInteger(requested) && requested >= 1 && requested <= MAX_ROUNDS_LIMIT ? requested : MAX_ROUNDS_DEFAULT;
  return { request, maxRounds, contextId: typeof message.contextId === "string" ? message.contextId : null };
}

export class RpcError extends Error {
  constructor(
    readonly code: number,
    message: string,
    readonly reason?: string,
  ) {
    super(message);
    this.name = "RpcError";
  }
}

function normaliseRequest(text: string): string {
  return text.replace(/\r\n/g, "\n").replace(/[ \t]+\n/g, "\n").trim();
}

// Every role prompt is part of the key, so editing a prompt never serves a plan made with the old one.
const PROMPTS_FINGERPRINT = digest([SCOUT_SYSTEM, ARCHITECT_SYSTEM, ARCHITECT_REVISE_SYSTEM, SKEPTIC_SYSTEM, REPAIR_SYSTEM].join("\n---\n"));

export function cacheKeyFor(request: string, maxRounds: number): string {
  return digest(`${knowledge.version}\n${PROMPTS_FINGERPRINT}\n${PLANNER_BEHAVIOUR_VERSION}\n${maxRounds}\n${normaliseRequest(request)}`);
}

async function createSession(ctx: A2AContext, message: { request: string; maxRounds: number; contextId: string | null }): Promise<SessionDoc> {
  const tokens = validateRequest(message.request).tokens;
  const now = (ctx.now ?? (() => new Date()))();
  const sessionId = randomUUID();
  const cacheKey = cacheKeyFor(message.request, message.maxRounds);
  const cached = await ctx.deps.store.getCache(cacheKey);
  const base: SessionDoc = {
    sessionId,
    contextId: message.contextId ?? randomUUID(),
    callerId: ctx.caller.callerId,
    status: "submitted",
    phase: "intake",
    maxRounds: message.maxRounds,
    cancelRequested: false,
    request: message.request,
    requestTokens: tokens,
    knowledgeVersion: knowledge.version,
    cacheKey,
    cacheHit: false,
    runId: null,
    steps: {},
    plan: null,
    artifacts: null,
    error: null,
    history: [{ at: now.toISOString(), phase: "intake", note: "Request accepted" }],
    createdAt: now.toISOString(),
    updatedAt: now.toISOString(),
    expiresAt: expiryFrom(now, SESSION_TTL_DAYS),
  };
  if (cached) {
    // Same knowledge version, same request, same round budget: return the stored plan without new model calls.
    const done: SessionDoc = {
      ...base,
      status: "completed",
      phase: "done",
      cacheHit: true,
      plan: cached.plan,
      artifacts: cached.artifacts,
      history: [...base.history, { at: now.toISOString(), phase: "done", note: "Served from the plan cache" }],
    };
    await ctx.deps.store.create(done);
    return done;
  }
  await ctx.deps.store.create(base);
  const runId = await ctx.startRun(sessionId);
  if (runId) await ctx.deps.store.update(sessionId, { runId });
  return { ...base, runId };
}

async function loadOwned(ctx: A2AContext, id: unknown): Promise<SessionDoc> {
  if (typeof id !== "string" || !id) throw new RpcError(ERR.invalidParams, "params.id is required");
  const session = await ctx.deps.store.get(id).catch(() => null);
  if (!session || session.callerId !== ctx.caller.callerId) {
    // Same answer for "missing" and "someone else's": do not reveal which tasks exist.
    throw new RpcError(ERR.taskNotFound, "task not found", "TASK_NOT_FOUND");
  }
  return session;
}

async function waitForTerminal(ctx: A2AContext, sessionId: string): Promise<SessionDoc> {
  const deadline = Date.now() + (ctx.blockingWaitMs ?? BLOCKING_WAIT_MS);
  for (;;) {
    const session = await ctx.deps.store.get(sessionId);
    if (!session) throw new RpcError(ERR.taskNotFound, "task not found", "TASK_NOT_FOUND");
    if (isTerminal(session.status) || Date.now() >= deadline) return session;
    await new Promise((resolve) => setTimeout(resolve, ctx.pollMs ?? POLL_MS));
  }
}

function storeError(error: unknown): RpcError {
  if (error instanceof StoreUnavailableError) return new RpcError(ERR.internal, "the session store is unavailable; try again shortly", "STORE_UNAVAILABLE");
  if (error instanceof PipelineError) {
    if (error.code === "REQUEST_TOO_LARGE") return new RpcError(ERR.invalidParams, error.message, "REQUEST_TOO_LARGE");
    if (error.code === "INVALID_REQUEST") return new RpcError(ERR.invalidParams, error.message, "INVALID_REQUEST");
  }
  return new RpcError(ERR.internal, "internal error", "INTERNAL");
}

async function sendMessage(ctx: A2AContext, params: unknown, id: JsonRpcId): Promise<Response> {
  const message = readMessage(params);
  const session = await createSession(ctx, message);
  const config = ((params as Record<string, unknown>)?.configuration ?? {}) as Record<string, unknown>;
  if (session.status === "completed" || config.returnImmediately === true) {
    return rpcResult(id, { task: taskOf(session) });
  }
  const settled = await waitForTerminal(ctx, session.sessionId);
  return rpcResult(id, { task: taskOf(settled) });
}

async function getTask(ctx: A2AContext, params: unknown, id: JsonRpcId): Promise<Response> {
  const session = await loadOwned(ctx, (params as Record<string, unknown>)?.id);
  return rpcResult(id, taskOf(session));
}

async function cancelTask(ctx: A2AContext, params: unknown, id: JsonRpcId): Promise<Response> {
  const session = await loadOwned(ctx, (params as Record<string, unknown>)?.id);
  if (isTerminal(session.status)) {
    return rpcError(id, ERR.taskNotCancelable, `task is already ${session.status}`, "TASK_NOT_CANCELABLE");
  }
  await cancelSession(ctx.deps, session.sessionId);
  const after = await loadOwned(ctx, session.sessionId);
  return rpcResult(id, taskOf(after));
}

function sseEvent(id: JsonRpcId, result: Record<string, unknown>): string {
  return `id: ${id ?? ""}\ndata: ${JSON.stringify({ jsonrpc: "2.0", id, result })}\n\n`;
}

async function streamMessage(ctx: A2AContext, params: unknown, id: JsonRpcId): Promise<Response> {
  const message = readMessage(params);
  const session = await createSession(ctx, message);
  const encoder = new TextEncoder();
  const pollMs = ctx.pollMs ?? POLL_MS;
  const stream = new ReadableStream<Uint8Array>({
    async start(controller) {
      try {
        const first = await ctx.deps.store.get(session.sessionId);
        let current = first ?? session;
        controller.enqueue(encoder.encode(sseEvent(id, { task: taskOf(current) })));
        // Nothing has been announced yet, so the first pass always sends the current status. That covers a task
        // already finished when the stream opened (for example a cache hit), which must still send its terminal
        // status and artifacts rather than ending after the Task event.
        let lastPhase: string | null = null;
        let lastStatus: string | null = null;
        const deadline = Date.now() + 10 * 60 * 1000;
        for (;;) {
          if (current.phase !== lastPhase || current.status !== lastStatus) {
            lastPhase = current.phase;
            lastStatus = current.status;
            controller.enqueue(
              encoder.encode(
                sseEvent(id, {
                  statusUpdate: {
                    taskId: current.sessionId,
                    contextId: current.contextId,
                    status: taskOf(current).status,
                    metadata: { phase: current.phase },
                  },
                }),
              ),
            );
          }
          if (isTerminal(current.status)) {
            for (const artifact of artifactsOf(current)) {
              controller.enqueue(
                encoder.encode(sseEvent(id, { artifactUpdate: { taskId: current.sessionId, contextId: current.contextId, artifact, lastChunk: true } })),
              );
            }
            break;
          }
          if (Date.now() >= deadline) break;
          await new Promise((resolve) => setTimeout(resolve, pollMs));
          const next = await ctx.deps.store.get(session.sessionId);
          if (!next) break;
          current = next;
        }
      } catch {
        // The stream ends; the client can recover with GetTask, which reads the durable record.
      } finally {
        controller.close();
      }
    },
  });
  return new Response(stream, {
    headers: {
      "content-type": "text/event-stream",
      "cache-control": "no-cache, no-transform",
      "A2A-Version": A2A_VERSION,
    },
  });
}

/** Agent Card (spec 8.2). The URL comes from the request origin, so the same code serves any deployment. */
export function agentCard(origin: string): Record<string, unknown> {
  return {
    name: "Agent Skill Planner",
    description:
      "Plans how an AI agent should use the skill library: which skills to load, when to load each one, how they combine, and the ordered steps with gates. NVIDIA NIM agents plan collaboratively over a durable session.",
    provider: { organization: "Liam Le", url: "https://my-profile-lelekhoa1812s-projects.vercel.app" },
    documentationUrl: `${origin}/`,
    version: "1.0.0",
    supportedInterfaces: [{ url: `${origin}/a2a`, protocolBinding: "JSONRPC", protocolVersion: A2A_VERSION }],
    capabilities: { streaming: true, pushNotifications: false, extendedAgentCard: false },
    defaultInputModes: ["text/plain", "application/json"],
    defaultOutputModes: ["text/markdown", "application/json"],
    skills: [
      {
        id: "plan-skill-combination",
        name: "Plan skill combination",
        description: `Given a task of up to ${MAX_REQUEST_TOKENS} tokens, returns a step-by-step plan: the skills to load, when to load each one, the combination rules, and gates. Knowledge version ${knowledge.version}.`,
        tags: ["planning", "skills", "agents", "a2a", "nim"],
        examples: ["Fix a failing login test, then open a pull request with a changelog entry.", "Pressure-test a payment flow before release."],
        inputModes: ["text/plain", "application/json"],
        outputModes: ["text/markdown", "application/json"],
      },
    ],
    securitySchemes: {
      bearer: { httpAuthSecurityScheme: { scheme: "Bearer", description: "Token issued to a registered caller." } },
    },
    securityRequirements: [{ schemes: { bearer: { list: [] } } }],
  };
}

/** Dispatch one JSON-RPC request. Returns a Response (JSON, or an SSE stream for streaming methods). */
export async function handleJsonRpc(request: Request, ctx: A2AContext): Promise<Response> {
  const declared = request.headers.get("a2a-version");
  if (declared && declared.trim() !== A2A_VERSION) {
    return rpcError(null, ERR.versionNotSupported, `A2A version ${declared} is not supported; use ${A2A_VERSION}`, "VERSION_NOT_SUPPORTED", 400);
  }
  let body: unknown;
  try {
    body = await request.json();
  } catch {
    return rpcError(null, ERR.parse, "request body is not valid JSON", "PARSE_ERROR", 400);
  }
  const envelope = (body ?? {}) as Record<string, unknown>;
  const id: JsonRpcId = typeof envelope.id === "string" || typeof envelope.id === "number" ? envelope.id : null;
  if (envelope.jsonrpc !== "2.0" || typeof envelope.method !== "string") {
    return rpcError(id, ERR.invalidRequest, "expected a JSON-RPC 2.0 request with a method", "INVALID_REQUEST", 400);
  }
  try {
    switch (envelope.method) {
      case "SendMessage":
        return await sendMessage(ctx, envelope.params, id);
      case "SendStreamingMessage":
        return await streamMessage(ctx, envelope.params, id);
      case "GetTask":
        return await getTask(ctx, envelope.params, id);
      case "CancelTask":
        return await cancelTask(ctx, envelope.params, id);
      case "GetExtendedAgentCard":
        return rpcError(id, ERR.unsupportedOperation, "this agent has no extended card", "UNSUPPORTED_OPERATION");
      default:
        return rpcError(id, ERR.methodNotFound, `method ${envelope.method} is not supported`, "METHOD_NOT_FOUND", 404);
    }
  } catch (error) {
    if (error instanceof RpcError) return rpcError(id, error.code, error.message, error.reason);
    if (error instanceof PipelineError && error.code === "NOT_FOUND") return rpcError(id, ERR.taskNotFound, "task not found", "TASK_NOT_FOUND");
    const mapped = storeError(error);
    if (mapped.reason === "INTERNAL") console.error(`A2A ${envelope.method} failed: ${error instanceof Error ? error.name : "Error"}`);
    return rpcError(id, mapped.code, mapped.message, mapped.reason);
  }
}

