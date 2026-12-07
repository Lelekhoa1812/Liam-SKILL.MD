import { createHash, randomBytes } from "node:crypto";
import type { Caller } from "../auth";

export const VISITOR_COOKIE = "planner_visitor";
const VISITOR_PATTERN = /(?:^|;\s*)planner_visitor=([a-f0-9]{32})(?:;|$)/;
const THIRTY_DAYS_SECONDS = 60 * 60 * 24 * 30;

export type Visitor = { id: string; setCookie: string | null };

/**
 * A browser's visitor id is a random cookie. It owns the browser's planning tasks and never reaches the model.
 * The chat holds no planner token: the server gives each visitor a caller identity of its own.
 */
export function visitorFrom(request: Request): Visitor {
  const match = VISITOR_PATTERN.exec(request.headers.get("cookie") ?? "");
  if (match) return { id: match[1], setCookie: null };
  const id = randomBytes(16).toString("hex");
  const secure = new URL(request.url).protocol === "https:";
  const attributes = [`${VISITOR_COOKIE}=${id}`, "Path=/", "HttpOnly", "SameSite=Lax", `Max-Age=${THIRTY_DAYS_SECONDS}`];
  if (secure) attributes.push("Secure");
  return { id, setCookie: attributes.join("; ") };
}

export function callerFor(visitorId: string): Caller {
  return { callerId: `web:${sha256(visitorId).slice(0, 24)}` };
}

/** The client address the platform reports. It is used only to build a hashed rate-limit key. */
export function clientIp(request: Request): string {
  const forwarded = request.headers.get("x-forwarded-for")?.split(",")[0]?.trim();
  return forwarded || request.headers.get("x-real-ip")?.trim() || "unknown";
}

/** A rate-limit key for an address. The raw address is never stored. */
export function ipKey(ip: string): string {
  return sha256(`ip:${ip}`).slice(0, 32);
}

function sha256(value: string): string {
  return createHash("sha256").update(value).digest("hex");
}
