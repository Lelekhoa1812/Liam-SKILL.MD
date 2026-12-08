// robots.txt check, used before automated retrieval. The skill honours robots.txt; it never
// works around it. This follows the matching rules of RFC 9309: the most specific group for the
// agent applies, the longest matching path wins, and Allow wins a tie.

export function parseRobots(text) {
  const groups = [];
  let current = null;
  let lastWasAgent = false;
  for (const raw of String(text).split(/\r?\n/)) {
    const line = raw.replace(/#.*/, "").trim();
    if (!line) continue;
    const index = line.indexOf(":");
    if (index < 0) continue;
    const key = line.slice(0, index).trim().toLowerCase();
    const value = line.slice(index + 1).trim();
    if (key === "user-agent") {
      if (!current || !lastWasAgent) {
        current = { agents: [], rules: [] };
        groups.push(current);
      }
      current.agents.push(value.toLowerCase());
      lastWasAgent = true;
    } else if ((key === "allow" || key === "disallow") && current) {
      current.rules.push({ allow: key === "allow", path: value });
      lastWasAgent = false;
    } else {
      lastWasAgent = false;
    }
  }
  return groups;
}

function patternToRegex(pattern) {
  const anchored = pattern.endsWith("$");
  const body = anchored ? pattern.slice(0, -1) : pattern;
  const escaped = body.replace(/[.+?^${}()|[\]\\]/g, "\\$&").replace(/\*/g, ".*");
  return new RegExp(`^${escaped}${anchored ? "$" : ""}`);
}

export function isAllowed(robotsText, userAgent, pathAndQuery) {
  const groups = parseRobots(robotsText);
  const agent = String(userAgent).toLowerCase();
  let best = null;
  let bestLength = -1;
  for (const group of groups) {
    for (const name of group.agents) {
      if (name === "*" ? false : agent.includes(name) && name.length > bestLength) {
        best = group;
        bestLength = name.length;
      }
    }
  }
  if (!best) best = groups.find((g) => g.agents.includes("*")) || null;
  if (!best) return { allowed: true, reason: "no matching group" };
  let verdict = { allowed: true, reason: "no matching rule", matched: null };
  let matchedLength = -1;
  for (const rule of best.rules) {
    if (rule.path === "") continue; // an empty Disallow allows everything
    if (patternToRegex(rule.path).test(pathAndQuery)) {
      const length = rule.path.length;
      if (length > matchedLength || (length === matchedLength && rule.allow)) {
        matchedLength = length;
        verdict = { allowed: rule.allow, reason: rule.allow ? "allowed by rule" : "disallowed by rule", matched: `${rule.allow ? "Allow" : "Disallow"}: ${rule.path}` };
      }
    }
  }
  return verdict;
}

const PRIVATE_HOST = /^(localhost|.*\.localhost|.*\.local|.*\.internal)$/i;

export function robotsUrlFor(target) {
  let parsed;
  try { parsed = new URL(target); } catch { return { ok: false, reason: "not a valid URL" }; }
  if (parsed.protocol !== "https:" && parsed.protocol !== "http:") return { ok: false, reason: "only http and https are checked" };
  if (parsed.username || parsed.password) return { ok: false, reason: "URLs with credentials are refused" };
  const host = parsed.hostname;
  if (PRIVATE_HOST.test(host) || /^\[?(::1|fe80:|fc|fd)/i.test(host) || /^(127\.|10\.|192\.168\.|169\.254\.|172\.(1[6-9]|2\d|3[01])\.|0\.)/.test(host)) {
    return { ok: false, reason: "private and local hosts are not fetched" };
  }
  return { ok: true, robots: `${parsed.origin}/robots.txt`, path: `${parsed.pathname}${parsed.search}` };
}

// Fetch robots.txt with a timeout and a size cap. A 4xx means "no restrictions" per RFC 9309; a
// 5xx or a network failure is reported as unreachable, and the caller should treat it as disallow.
export async function checkRobots(target, { userAgent = "advanced-browser", timeoutMs = 8000, fetchImpl = globalThis.fetch } = {}) {
  const planned = robotsUrlFor(target);
  if (!planned.ok) return { checked: false, allowed: false, reason: planned.reason };
  try {
    const response = await fetchImpl(planned.robots, {
      headers: { "user-agent": userAgent },
      redirect: "manual",
      signal: AbortSignal.timeout(timeoutMs),
    });
    if (response.status >= 300 && response.status < 400) return { checked: true, allowed: false, reason: `robots.txt redirected (${response.status}); treat as disallowed until a person confirms` };
    if (response.status >= 400 && response.status < 500) return { checked: true, allowed: true, reason: `robots.txt returned ${response.status}: no restrictions published` };
    if (response.status >= 500) return { checked: true, allowed: false, reason: `robots.txt returned ${response.status}: treat as disallowed` };
    const text = (await response.text()).slice(0, 512 * 1024);
    return { checked: true, robots: planned.robots, ...isAllowed(text, userAgent, planned.path) };
  } catch (error) {
    return { checked: false, allowed: false, reason: `robots.txt could not be fetched: ${error.name}` };
  }
}
