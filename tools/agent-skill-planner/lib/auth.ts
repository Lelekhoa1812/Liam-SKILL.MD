import { createHash, timingSafeEqual } from "node:crypto";

/**
 * Bearer authentication for callers. Tokens are configured in PLANNER_CLIENT_TOKENS as a comma-separated
 * list. Only their SHA-256 digests are compared, and a caller is identified by a short digest prefix, so
 * a token is never stored, logged or returned. With no tokens configured, every request is refused.
 */
export function digest(value: string): string {
  return createHash("sha256").update(value).digest("hex");
}

export function configuredDigests(env: Record<string, string | undefined> = process.env): string[] {
  return (env.PLANNER_CLIENT_TOKENS ?? "")
    .split(",")
    .map((token) => token.trim())
    .filter((token) => token.length >= 24)
    .map(digest);
}

export function bearerToken(header: string | null): string | null {
  if (!header) return null;
  const match = /^Bearer\s+(\S+)\s*$/i.exec(header.trim());
  return match ? match[1] : null;
}

export type Caller = { callerId: string };

export function authenticate(header: string | null, env: Record<string, string | undefined> = process.env): Caller | null {
  const token = bearerToken(header);
  if (!token) return null;
  const presented = Buffer.from(digest(token));
  for (const expected of configuredDigests(env)) {
    const candidate = Buffer.from(expected);
    if (candidate.length === presented.length && timingSafeEqual(candidate, presented)) {
      return { callerId: digest(token).slice(0, 16) };
    }
  }
  return null;
}
