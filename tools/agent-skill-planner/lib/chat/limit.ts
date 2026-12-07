import type { Collection } from "mongodb";
import { markMongoDown, mongoIsQuiet, getDb } from "../db/client";
import { ipKey } from "./identity";

export type Limit = { bucket: "chat" | "plan"; limit: number; windowMs: number };

/** Chat turns are cheap; plans run a multi-agent pipeline, so they get a much smaller daily allowance. */
export const CHAT_LIMIT: Limit = { bucket: "chat", limit: 30, windowMs: 60 * 60 * 1000 };
export const PLAN_LIMIT: Limit = { bucket: "plan", limit: 5, windowMs: 24 * 60 * 60 * 1000 };

export interface CounterStore {
  /** Adds one to the counter at key and returns the new count. The counter may expire after expiresAt. */
  increment(key: string, expiresAt: Date): Promise<number>;
}

export class MemoryCounterStore implements CounterStore {
  private readonly counters = new Map<string, { count: number; expiresAt: number }>();

  constructor(private readonly now: () => number = Date.now) {}

  async increment(key: string, expiresAt: Date): Promise<number> {
    const current = this.now();
    for (const [name, entry] of this.counters) {
      if (entry.expiresAt <= current) this.counters.delete(name);
    }
    const entry = this.counters.get(key) ?? { count: 0, expiresAt: expiresAt.getTime() };
    entry.count += 1;
    this.counters.set(key, entry);
    return entry.count;
  }
}

type CounterDoc = { _id: string; count: number; expiresAt: Date };

/** Counters shared by every instance, expired by a MongoDB TTL index. */
export class MongoCounterStore implements CounterStore {
  private indexed: Promise<unknown> | null = null;

  constructor(private readonly collection: Collection<CounterDoc>) {}

  async increment(key: string, expiresAt: Date): Promise<number> {
    this.indexed ??= this.collection.createIndex({ expiresAt: 1 }, { expireAfterSeconds: 0 }).catch((error: unknown) => {
      this.indexed = null;
      throw error;
    });
    await this.indexed;
    const result = (await this.collection.findOneAndUpdate(
      { _id: key },
      { $inc: { count: 1 }, $setOnInsert: { expiresAt } },
      { upsert: true, returnDocument: "after" },
    )) as unknown;
    const doc = (result && typeof result === "object" && "value" in result
      ? (result as { value: CounterDoc | null }).value
      : result) as CounterDoc | null;
    return doc?.count ?? 1;
  }
}

/** Uses MongoDB when it is reachable, and an in-memory counter when it is not, so a database outage never blocks the chat. */
export class FallbackCounterStore implements CounterStore {
  constructor(
    private readonly primary: CounterStore | null,
    private readonly fallback: CounterStore,
    private readonly onPrimaryError: () => void = () => undefined,
  ) {}

  async increment(key: string, expiresAt: Date): Promise<number> {
    if (this.primary) {
      try {
        return await this.primary.increment(key, expiresAt);
      } catch {
        this.onPrimaryError();
      }
    }
    return this.fallback.increment(key, expiresAt);
  }
}

let memory: MemoryCounterStore | undefined;

/** The counter store for this deployment: MongoDB when configured and healthy, memory otherwise. */
export function limitStore(): CounterStore {
  memory ??= new MemoryCounterStore();
  const primary = process.env.MONGODB_URI && !mongoIsQuiet()
    ? new MongoCounterStore(getDb().collection<CounterDoc>("chat_limits"))
    : null;
  return new FallbackCounterStore(primary, memory, () => markMongoDown());
}

export type Decision = { allowed: boolean; remaining: number; retryAfterSec: number };

/** Counts one request in the current window for an address. The window is fixed, not sliding. */
export async function consume(store: CounterStore, ip: string, limit: Limit, now = Date.now()): Promise<Decision> {
  const windowStart = Math.floor(now / limit.windowMs) * limit.windowMs;
  const windowEnd = windowStart + limit.windowMs;
  const key = `${limit.bucket}:${ipKey(ip)}:${windowStart}`;
  const count = await store.increment(key, new Date(windowEnd + 60_000));
  const allowed = count <= limit.limit;
  return {
    allowed,
    remaining: Math.max(0, limit.limit - count),
    retryAfterSec: allowed ? 0 : Math.max(1, Math.ceil((windowEnd - now) / 1000)),
  };
}
