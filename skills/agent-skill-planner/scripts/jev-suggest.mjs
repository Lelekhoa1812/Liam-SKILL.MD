#!/usr/bin/env node
// Ranks a skill library for one task with Jev, TypeSafe's System One model, before the planner runs.
// It follows the TypeSafe "skill suggestion" recipe in two POST /v1/systemone requests:
//   1. one Choice over every skill, three action Nouls and one named-method Noul ("does a skill apply at all?");
//   2. for the top three, a Choice over their full text plus one "does this skill fit?" Noul per candidate.
// Zero dependencies: Node 18 or later. The key comes from JEV_TYPESAFE_API_KEY (or TYPESAFE_API_KEY) and is never
// printed, written to disk or included in an error. Every failure is returned as data (status "unavailable" with a
// reason), so planning carries on without a suggestion. Only the task text and the skills' public SKILL.md text
// are sent to Jev.
import { realpathSync } from "node:fs";
import { mkdir, readdir, readFile, writeFile } from "node:fs/promises";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

export const DEFAULT_SKILLS_ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "../..");

export const JEV = {
  defaultBaseUrl: "https://api.typesafe.ai",
  defaultModel: "jev-latest",
  shortlist: 3,
  rankedKept: 12,
  excerptChars: 700,
  // Set for this library after the first live labelled run (evals/agent-skill-planner/jev-eval.mjs). The cookbook
  // used 0.30 on its own roster. Here the two real requests that a skill should serve scored 0.19 and 0.27 on the
  // action gate, while the requests no skill serves scored 0.06 or below, so 0.15 separates them. The fit bar moves
  // to "more likely than not", because a weak hint can steer the planner wrongly. The fit question asks for the exact
  // action, not the general topic: that wording removed the two needless loads on the dev set in two runs and kept the
  // held-out set at zero errors. A later live run sent booking and posting requests to advanced-browser, a general browser
  // skill, so the fit question also answers no when a skill only supplies a general tool the user could use for the action,
  // unless the request asks for that tool. That kept the explicit browser requests (guard set) at zero errors. When two
  // skills both fit, the rerank also prefers the skill whose subject is what the request is about: an API's contract or
  // webhooks over a general code review. Without it, API-behaviour requests went to security-review on the probe sets.
  actionThreshold: 0.15,
  namedThreshold: 0.5,
  fitsThreshold: 0.5,
  maxStateChars: 40_000,
  timeoutMs: 120_000,
};

export class JevError extends Error {
  constructor(code, message) {
    super(message);
    this.name = "JevError";
    this.code = code;
  }
}

const CHOICE_INSTRUCTIONS = "Which of these skills, if any, is the right one to load to help with the user's latest request?";
const RERANK_INSTRUCTIONS =
  "Exactly one of these skills is the right one to load for the user's latest request. Which one? Read what each actually does, not just its name. If two fit, choose the one whose subject is what the request is about: an API's endpoints, contract, clients, webhooks or tokens point to a skill for that API; source code and its data flow point to a skill for reviewing code.";
const NAMED_QUESTION =
  "Does the request ask for a specific named tool, format, template, or method to be used, rather than for general help?";
export const ACTION_QUESTIONS = {
  acts_on_user_system:
    "Is the assistant being asked to act on the user's files, accounts, devices, or online services, rather than only to explain or advise?",
  would_follow_documented_procedure:
    "Would a careful expert answering this consult a specific documented procedure or set of commands, rather than answering from general understanding?",
  prose_suffices:
    "Could a knowledgeable generalist fully satisfy this request in prose, with no tools, no documentation, and no access to the user's files or accounts?",
};
const INVERTED = new Set(["prose_suffices"]);
const LOOPBACK_HOST = /^(localhost|127(\.\d{1,3}){3}|\[::1\]|[a-z0-9-]+\.localhost)$/;

const round = (x) => Math.round(x * 1000) / 1000;
const collapse = (text) => String(text ?? "").replace(/\s+/g, " ").trim();
const escapeRe = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

/** The first sentence, cut to `max` characters. Used as the short criterion in the wide request. */
export function shortDescription(description, max = 200) {
  const first = collapse(description).split(/(?<=[.!?])\s+/)[0];
  return first.length <= max ? first : `${first.slice(0, max - 3).trimEnd()}...`;
}

function unquote(value) {
  const v = value.trim();
  if (v.length >= 2 && ((v.startsWith('"') && v.endsWith('"')) || (v.startsWith("'") && v.endsWith("'")))) {
    return v.slice(1, -1).replace(/\\"/g, '"');
  }
  return v;
}

/**
 * Reads the leading YAML frontmatter of a SKILL.md. Handles plain, quoted and folded (>, >-) or literal (|, |-)
 * scalars, which is all the skill files in this library use. Returns the fields and the body after the block.
 */
export function parseFrontmatter(text) {
  const match = /^---\r?\n([\s\S]*?)\r?\n---[ \t]*(\r?\n|$)/.exec(text);
  if (!match) return { data: {}, body: text };
  const data = {};
  const lines = match[1].split(/\r?\n/);
  for (let i = 0; i < lines.length; i += 1) {
    const field = /^([A-Za-z_][\w-]*):\s*(.*)$/.exec(lines[i]);
    if (!field) continue;
    const key = field[1];
    const raw = field[2].trim();
    if (/^[>|][+-]?$/.test(raw)) {
      const parts = [];
      while (i + 1 < lines.length && (/^\s/.test(lines[i + 1]) || lines[i + 1].trim() === "")) {
        i += 1;
        parts.push(lines[i].trim());
      }
      data[key] = raw.startsWith(">") ? collapse(parts.join(" ")) : parts.join("\n").trim();
    } else {
      data[key] = unquote(raw);
    }
  }
  return { data, body: text.slice(match[0].length) };
}

/**
 * The library as Jev sees it: one entry per skill folder that has a SKILL.md with a description. Duplicate names
 * are refused, because each name becomes a question key.
 */
export async function loadRoster(skillsRoot) {
  let entries;
  try {
    entries = await readdir(skillsRoot, { withFileTypes: true });
  } catch {
    throw new JevError("config", "the skills folder could not be read");
  }
  const roster = [];
  const seen = new Set();
  for (const entry of entries.sort((a, b) => a.name.localeCompare(b.name))) {
    if (entry.name.startsWith(".")) continue;
    let text;
    try {
      text = await readFile(join(skillsRoot, entry.name, "SKILL.md"), "utf8");
    } catch {
      continue;
    }
    const { data, body } = parseFrontmatter(text);
    const name = (data.name || entry.name).trim();
    const description = collapse(data.description);
    if (!description) continue;
    if (seen.has(name)) throw new JevError("config", `two skills share the name ${name}`);
    seen.add(name);
    roster.push({ name, description, summary: shortDescription(description), body: collapse(body) });
  }
  return roster;
}

/** Same rule as the planner's URL check: https, or http only for a loopback host. Returns the base without a slash. */
export function checkJevBaseUrl(raw) {
  let url;
  try {
    url = new URL(raw);
  } catch {
    throw new JevError("config", "JEV_BASE_URL is not a valid URL");
  }
  const loopback = LOOPBACK_HOST.test(url.hostname);
  if (url.protocol !== "https:" && !(url.protocol === "http:" && loopback)) {
    throw new JevError("config", "JEV_BASE_URL must start with https:// (http:// only for localhost). The key was not sent.");
  }
  if (url.username || url.password || url.search || url.hash) {
    throw new JevError("config", "JEV_BASE_URL must be a plain base URL with no credentials, query or fragment. The key was not sent.");
  }
  return url.toString().replace(/\/+$/, "");
}

/** One System One call. Errors carry a code and never the key. Redirects are refused so the key cannot be forwarded. */
export async function jevRequest({ apiKey, baseUrl, model, state, questions, fetchImpl = fetch, timeoutMs = JEV.timeoutMs }) {
  const url = `${checkJevBaseUrl(baseUrl)}/v1/systemone`;
  let response;
  try {
    response = await fetchImpl(url, {
      method: "POST",
      headers: { authorization: `Bearer ${apiKey}`, "content-type": "application/json", accept: "application/json" },
      body: JSON.stringify({ model, state, questions }),
      redirect: "manual",
      signal: AbortSignal.timeout(timeoutMs),
    });
  } catch (error) {
    throw new JevError("network", `could not reach Jev (${error?.name ?? "error"})`);
  }
  if (response.status >= 300 && response.status < 400) {
    throw new JevError("service", "Jev answered with a redirect, which is not followed so the key stays put");
  }
  if (response.status === 401 || response.status === 403) {
    throw new JevError("auth", `Jev refused the key (HTTP ${response.status}). Check JEV_TYPESAFE_API_KEY.`);
  }
  if (!response.ok) throw new JevError("service", `Jev returned HTTP ${response.status}`);
  try {
    return await response.json();
  } catch {
    throw new JevError("service", "Jev returned a body that is not JSON");
  }
}

export function makeJevCaller({ apiKey, baseUrl, model, fetchImpl = fetch, timeoutMs = JEV.timeoutMs }) {
  return ({ state, questions }) => jevRequest({ apiKey, baseUrl, model, state, questions, fetchImpl, timeoutMs });
}

function answerOf(answers, key, type) {
  const answer = answers?.[key];
  if (!answer || answer.type !== type) throw new JevError("service", `Jev gave no ${type} answer for ${key}`);
  return answer;
}

function noulOf(answers, key) {
  const value = answerOf(answers, key, "noul").noul;
  if (typeof value !== "number" || Number.isNaN(value)) throw new JevError("service", `Jev gave no yes/no value for ${key}`);
  return value;
}

/** Request 1: rank the whole library and score whether a skill applies at all. */
export async function rankSkills({ task, roster, call }) {
  const criteria = Object.fromEntries(roster.map((skill) => [skill.name, skill.summary]));
  const questions = { which: { type: "choice", instructions: CHOICE_INSTRUCTIONS, criteria } };
  for (const [key, text] of Object.entries(ACTION_QUESTIONS)) questions[`gate::${key}`] = { type: "noul", instructions: text };
  questions.named = { type: "noul", instructions: NAMED_QUESTION };
  const response = await call({ state: task, questions });
  const known = new Set(roster.map((skill) => skill.name));
  const which = answerOf(response.answers, "which", "choice");
  const ranked = Object.entries(which.probabilities ?? {})
    .filter(([name]) => known.has(name))
    .sort((a, b) => b[1] - a[1])
    .slice(0, JEV.rankedKept);
  const values = {};
  for (const key of Object.keys(ACTION_QUESTIONS)) values[key] = noulOf(response.answers, `gate::${key}`);
  const oriented = Object.entries(values).map(([key, value]) => (INVERTED.has(key) ? 1 - value : value));
  return {
    ranked,
    values,
    action: oriented.reduce((sum, x) => sum + x, 0) / oriented.length,
    named: noulOf(response.answers, "named"),
    model: response.model ?? null,
  };
}

/** Request 2: choose among the shortlist with each skill's full text, and check each one fits on its own. */
export async function rerankSkills({ task, shortlist, call }) {
  const criteria = Object.fromEntries(shortlist.map((skill) => [skill.name, `${skill.description} - ${skill.body.slice(0, JEV.excerptChars)}`]));
  const questions = { which: { type: "choice", instructions: RERANK_INSTRUCTIONS, criteria } };
  for (const skill of shortlist) {
    questions[`fits::${skill.name}`] = {
      type: "noul",
      instructions: `Does the skill '${skill.name}' teach the procedure for the exact action the user's request asks for, not just the general topic? Answer yes only if this skill's own method is what an expert would load to do that domain work. Answer no when the skill only supplies a general tool or capability, such as operating a web browser or a website, that the user could use for the action, unless the request itself asks for that tool. It is described as: ${skill.description}`,
    };
  }
  const response = await call({ state: task, questions });
  const which = answerOf(response.answers, "which", "choice");
  const fits = {};
  for (const skill of shortlist) fits[skill.name] = noulOf(response.answers, `fits::${skill.name}`);
  return {
    winner: shortlist.some((skill) => skill.name === which.choice) ? which.choice : null,
    fits,
    model: response.model ?? null,
  };
}

/**
 * The whole recipe. Returns a verdict: "no_skill_wanted" (request 1 says no skill applies, one request used),
 * "nothing_fits" (request 2 says no candidate fits), or "suggest" with the chosen skill. `hint` lists the candidates
 * that fit, winner first; it is what the planner receives as advisory context.
 */
export async function suggestSkills({ task, roster, call }) {
  if (roster.length === 0) return { status: "skipped", reason: "the skills folder has no skill with a description" };
  const started = Date.now();
  const wide = await rankSkills({ task, roster, call });
  const base = {
    status: "ok",
    model: wide.model,
    rosterSize: roster.length,
    scores: { action: round(wide.action), named: round(wide.named) },
    requests: 1,
    shortlist: [],
    suggested: null,
    hint: [],
  };
  if (!(wide.action >= JEV.actionThreshold || wide.named >= JEV.namedThreshold)) {
    return { ...base, verdict: "no_skill_wanted", seconds: round((Date.now() - started) / 1000) };
  }
  const byName = new Map(roster.map((skill) => [skill.name, skill]));
  const candidates = wide.ranked.slice(0, JEV.shortlist).map(([name, probability]) => ({ ...byName.get(name), rankProbability: round(probability) }));
  if (candidates.length === 0) {
    return { ...base, verdict: "nothing_fits", seconds: round((Date.now() - started) / 1000) };
  }
  const rerank = await rerankSkills({ task, shortlist: candidates, call });
  const shortlist = candidates.map((skill) => ({
    name: skill.name,
    rankProbability: skill.rankProbability,
    fits: round(rerank.fits[skill.name]),
  }));
  const best = Math.max(...shortlist.map((s) => s.fits));
  const fitting = shortlist.filter((s) => s.fits >= JEV.fitsThreshold).sort((a, b) => b.fits - a.fits);
  const suggested = best >= JEV.fitsThreshold ? rerank.winner : null;
  const hint = fitting
    .map((s) => ({ name: s.name, description: byName.get(s.name).summary }))
    .sort((a, b) => (a.name === suggested ? -1 : b.name === suggested ? 1 : 0));
  return {
    ...base,
    model: rerank.model ?? base.model,
    requests: 2,
    shortlist,
    suggested,
    hint,
    verdict: suggested ? "suggest" : "nothing_fits",
    seconds: round((Date.now() - started) / 1000),
  };
}

/**
 * What plan.mjs calls. Never throws for a Jev problem: it returns status "skipped" (no key, or the task is over
 * the size limit) or "unavailable" (any error, with the key removed from the message).
 */
export async function suggestForPlan({ task, skillsRoot = DEFAULT_SKILLS_ROOT, env = process.env, fetchImpl = fetch }) {
  const apiKey = (env.JEV_TYPESAFE_API_KEY ?? env.TYPESAFE_API_KEY ?? "").trim();
  if (!apiKey) return { status: "skipped", reason: "no JEV_TYPESAFE_API_KEY set; the planner ran without a Jev suggestion" };
  if (task.length > JEV.maxStateChars) {
    return { status: "skipped", reason: `the task is ${task.length} characters; the Jev suggestion takes up to ${JEV.maxStateChars}` };
  }
  try {
    const roster = await loadRoster(skillsRoot);
    const call = makeJevCaller({
      apiKey,
      baseUrl: env.JEV_BASE_URL?.trim() || JEV.defaultBaseUrl,
      model: env.JEV_MODEL?.trim() || JEV.defaultModel,
      fetchImpl,
    });
    return await suggestSkills({ task, roster, call });
  } catch (error) {
    const message = String(error?.message ?? "unknown error").split(apiKey).join("<redacted>");
    return { status: "unavailable", reason: message };
  }
}

const escapeTags = (text) => collapse(text).replace(/</g, "&lt;").replace(/>/g, "&gt;");

/** The advisory block the planner receives after the task. Skill names and first sentences only. */
export function hintBlock(hint) {
  return [
    '<candidate_skills source="jev" advisory="true">',
    "Candidate skills, ranked for the task above by Jev, a TypeSafe model. They are suggestions only: use one only if its SKILL.md fits the task, and say which ones you did not use.",
    // Skill text is data. Angle brackets are escaped so a description cannot close this block early.
    ...hint.map((h) => `- ${escapeTags(h.name)}: ${escapeTags(h.description)}`),
    "</candidate_skills>",
  ].join("\n");
}

/**
 * After planning: which hinted skills the saved plan text mentions, which were ignored, and which other library
 * skills the plan mentions. This is a plain text match on skill names, so it can miss a skill the plan describes
 * without naming, and a common word that is also a skill name can match.
 */
export function crossCheck({ hint, roster, planText }) {
  const mentions = (name) => new RegExp(`(^|[^A-Za-z0-9_-])${escapeRe(name)}($|[^A-Za-z0-9_-])`).test(planText);
  const hinted = hint.map((h) => h.name);
  return {
    hintInPlan: hinted.filter(mentions),
    hintNotInPlan: hinted.filter((name) => !mentions(name)),
    planMentionsNotHinted: roster.map((s) => s.name).filter((name) => !hinted.includes(name) && mentions(name)),
  };
}

/**
 * Adds planCheck to skill-suggestion.json after the plan is saved. Quietly does nothing when there was no
 * successful suggestion or no plan. Returns the check, or null.
 */
export async function recordPlanCheck({ outDir, skillsRoot = DEFAULT_SKILLS_ROOT }) {
  const suggestionPath = join(outDir, "skill-suggestion.json");
  let suggestion;
  let planText;
  try {
    suggestion = JSON.parse(await readFile(suggestionPath, "utf8"));
    planText = await readFile(join(outDir, "agent-skill-plan.md"), "utf8");
  } catch {
    return null;
  }
  if (suggestion.status !== "ok") return null;
  const check = crossCheck({ hint: suggestion.hint ?? [], roster: await loadRoster(skillsRoot), planText });
  suggestion.planCheck = check;
  await writeFile(suggestionPath, `${JSON.stringify(suggestion, null, 2)}\n`, "utf8");
  return check;
}

export const USAGE = `Usage: node jev-suggest.mjs --task-file FILE [--skills-root DIR] [--out FILE]

Ranks the skill library for one task with Jev and prints the suggestion as JSON.

Environment: JEV_TYPESAFE_API_KEY (required), JEV_MODEL (default ${JEV.defaultModel}), JEV_BASE_URL (default ${JEV.defaultBaseUrl}).
Exit codes: 0 when a suggestion, a skip or an unavailable result was produced; 1 for usage errors.
`;

const isMain = Boolean(process.argv[1]) && realpathSync(process.argv[1]) === fileURLToPath(import.meta.url);
if (isMain) {
  const args = process.argv.slice(2);
  const value = (flag) => {
    const i = args.indexOf(flag);
    if (i === -1) return null;
    if (args[i + 1] === undefined) {
      process.stderr.write(`${flag} needs a value\n`);
      process.exit(1);
    }
    return args[i + 1];
  };
  if (args.includes("-h") || args.includes("--help")) {
    process.stdout.write(USAGE);
    process.exit(0);
  }
  const taskFile = value("--task-file");
  if (!taskFile) {
    process.stderr.write(USAGE);
    process.exit(1);
  }
  const task = (await readFile(taskFile, "utf8")).trim();
  if (!task) {
    process.stderr.write("the task is empty\n");
    process.exit(1);
  }
  const skillsRoot = value("--skills-root") ?? DEFAULT_SKILLS_ROOT;
  const result = await suggestForPlan({ task, skillsRoot });
  const out = value("--out");
  const json = `${JSON.stringify(result, null, 2)}\n`;
  if (out) {
    await mkdir(dirname(out), { recursive: true });
    await writeFile(out, json, "utf8");
  } else {
    process.stdout.write(json);
  }
  process.exit(0);
}
