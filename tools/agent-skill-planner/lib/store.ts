import { getDb, markMongoDown, mongoIsQuiet } from "./db/client";
import type { Plan } from "./plan";

export type TaskStatus = "submitted" | "working" | "completed" | "failed" | "canceled";

/** A saved checkpoint: one agent turn, or one deterministic step. Re-running a step returns this instead of calling NIM. */
export type StepRecord = {
  key: string;
  role: string;
  model: string | null;
  ms: number;
  text: string;
  createdAt: string;
};

export type SessionHistoryItem = { at: string; phase: string; note: string };

export type SessionDoc = {
  sessionId: string;
  contextId: string;
  callerId: string;
  status: TaskStatus;
  phase: string;
  maxRounds: number;
  cancelRequested: boolean;
  request: string;
  requestTokens: number;
  knowledgeVersion: string;
  cacheKey: string;
  cacheHit: boolean;
  runId: string | null;
  steps: Record<string, StepRecord>;
  plan: Plan | null;
  artifacts: { planMarkdown: string; planJson: string; trace: string } | null;
  error: { code: string; message: string } | null;
  history: SessionHistoryItem[];
  createdAt: string;
  updatedAt: string;
  expiresAt: string;
};

export type CacheDoc = {
  cacheKey: string;
  sessionId: string;
  plan: Plan;
  artifacts: { planMarkdown: string; planJson: string; trace: string };
  createdAt: string;
  expiresAt: string;
};

export const SESSION_TTL_DAYS = 30;
export const CACHE_TTL_HOURS = 48;
const HISTORY_CAP = 200;

export interface SessionStore {
  create(doc: SessionDoc): Promise<void>;
  get(sessionId: string): Promise<SessionDoc | null>;
  update(sessionId: string, patch: Partial<Omit<SessionDoc, "sessionId" | "steps">>, note?: { phase: string; note: string }): Promise<void>;
  saveStep(sessionId: string, record: StepRecord): Promise<void>;
  requestCancel(sessionId: string): Promise<void>;
  getCache(cacheKey: string): Promise<CacheDoc | null>;
  putCache(doc: CacheDoc): Promise<void>;
}

export function stepKey(raw: string): string {
  return raw.replace(/[^A-Za-z0-9_-]/g, "_");
}

function nowIso(): string {
  return new Date().toISOString();
}

export function addHistory(history: SessionHistoryItem[], item: SessionHistoryItem): SessionHistoryItem[] {
  const next = [...history, item];
  return next.length > HISTORY_CAP ? next.slice(next.length - HISTORY_CAP) : next;
}

/** In-memory store, used by tests. Not durable across processes. */
export class MemorySessionStore implements SessionStore {
  private sessions = new Map<string, SessionDoc>();
  private cache = new Map<string, CacheDoc>();

  async create(doc: SessionDoc): Promise<void> {
    this.sessions.set(doc.sessionId, structuredClone(doc));
  }
  async get(sessionId: string): Promise<SessionDoc | null> {
    const doc = this.sessions.get(sessionId);
    return doc ? structuredClone(doc) : null;
  }
  async update(sessionId: string, patch: Partial<Omit<SessionDoc, "sessionId" | "steps">>, note?: { phase: string; note: string }): Promise<void> {
    const doc = this.sessions.get(sessionId);
    if (!doc) throw new Error(`unknown session ${sessionId}`);
    Object.assign(doc, patch, { updatedAt: nowIso() });
    if (note) doc.history = addHistory(doc.history, { at: nowIso(), ...note });
  }
  async saveStep(sessionId: string, record: StepRecord): Promise<void> {
    const doc = this.sessions.get(sessionId);
    if (!doc) throw new Error(`unknown session ${sessionId}`);
    doc.steps[stepKey(record.key)] = structuredClone(record);
  }
  async requestCancel(sessionId: string): Promise<void> {
    const doc = this.sessions.get(sessionId);
    if (doc) doc.cancelRequested = true;
  }
  async getCache(cacheKey: string): Promise<CacheDoc | null> {
    const doc = this.cache.get(cacheKey);
    if (!doc || Date.parse(doc.expiresAt) <= Date.now()) return null;
    return structuredClone(doc);
  }
  async putCache(doc: CacheDoc): Promise<void> {
    this.cache.set(doc.cacheKey, structuredClone(doc));
  }
}

/**
 * MongoDB store, sharing the profile app's connection (same MONGODB_URI). Sessions and cache live in
 * their own database (MONGODB_DB, default "agent_skill_planner") so they never mix with profile data.
 * Writes follow the profile's pattern: when Mongo fails, the store goes quiet for a while and the
 * caller gets a clear "unavailable" error rather than a silent loss.
 */
export class MongoSessionStore implements SessionStore {
  private indexed = false;

  private async sessions() {
    if (mongoIsQuiet()) throw new StoreUnavailableError("session store is cooling down after a recent failure");
    if (!process.env.MONGODB_URI) throw new StoreUnavailableError("MONGODB_URI is not set");
    return getDb().collection<SessionDoc>("planner_sessions");
  }
  private async cacheCollection() {
    if (mongoIsQuiet()) throw new StoreUnavailableError("session store is cooling down after a recent failure");
    if (!process.env.MONGODB_URI) throw new StoreUnavailableError("MONGODB_URI is not set");
    return getDb().collection<CacheDoc>("planner_cache");
  }

  private async ensureIndexes(): Promise<void> {
    if (this.indexed) return;
    try {
      const sessions = getDb().collection("planner_sessions");
      const cache = getDb().collection("planner_cache");
      await sessions.createIndex({ expiresAt: 1 }, { expireAfterSeconds: 0 });
      await sessions.createIndex({ callerId: 1, createdAt: -1 });
      await cache.createIndex({ cacheKey: 1 }, { unique: true });
      await cache.createIndex({ expiresAt: 1 }, { expireAfterSeconds: 0 });
      this.indexed = true;
    } catch (error) {
      markMongoDown();
      throw new StoreUnavailableError(`index setup failed: ${errorName(error)}`);
    }
  }

  private async run<T>(label: string, work: () => Promise<T>): Promise<T> {
    try {
      await this.ensureIndexes();
      return await work();
    } catch (error) {
      if (error instanceof StoreUnavailableError) throw error;
      markMongoDown();
      throw new StoreUnavailableError(`${label} failed: ${errorName(error)}`);
    }
  }

  async create(doc: SessionDoc): Promise<void> {
    await this.run("create session", async () => {
      await (await this.sessions()).insertOne(doc);
    });
  }
  async get(sessionId: string): Promise<SessionDoc | null> {
    return this.run("read session", async () => (await this.sessions()).findOne({ sessionId }));
  }
  async update(sessionId: string, patch: Partial<Omit<SessionDoc, "sessionId" | "steps">>, note?: { phase: string; note: string }): Promise<void> {
    await this.run("update session", async () => {
      const at = nowIso();
      const update: Record<string, unknown> = { $set: { ...patch, updatedAt: at } };
      if (note) update.$push = { history: { $each: [{ at, ...note }], $slice: -HISTORY_CAP } };
      await (await this.sessions()).updateOne({ sessionId }, update as never);
    });
  }
  async saveStep(sessionId: string, record: StepRecord): Promise<void> {
    await this.run("save step", async () => {
      await (await this.sessions()).updateOne({ sessionId }, { $set: { [`steps.${stepKey(record.key)}`]: record } } as never);
    });
  }
  async requestCancel(sessionId: string): Promise<void> {
    await this.run("request cancel", async () => {
      await (await this.sessions()).updateOne({ sessionId }, { $set: { cancelRequested: true, updatedAt: nowIso() } });
    });
  }
  async getCache(cacheKey: string): Promise<CacheDoc | null> {
    return this.run("read cache", async () => (await this.cacheCollection()).findOne({ cacheKey, expiresAt: { $gt: nowIso() } }));
  }
  async putCache(doc: CacheDoc): Promise<void> {
    await this.run("write cache", async () => {
      await (await this.cacheCollection()).replaceOne({ cacheKey: doc.cacheKey }, doc, { upsert: true });
    });
  }
}

export class StoreUnavailableError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "StoreUnavailableError";
  }
}

function errorName(error: unknown): string {
  return error instanceof Error ? error.name : "Error";
}

export function expiryFrom(now: Date, days: number): string {
  return new Date(now.getTime() + days * 24 * 60 * 60 * 1000).toISOString();
}

export function cacheExpiryFrom(now: Date): string {
  return new Date(now.getTime() + CACHE_TTL_HOURS * 60 * 60 * 1000).toISOString();
}
