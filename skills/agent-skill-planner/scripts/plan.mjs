#!/usr/bin/env node
// Sends a task to the Agent Skill Planner over A2A, waits for the plan, and writes its artifacts to disk.
// Zero dependencies: Node 18 or later. Reads PLANNER_URL (the service's base URL) and PLANNER_TOKEN (a caller
// bearer token) from the environment. PLANNER_URL must be https (http only for a loopback host), and redirects are
// not followed, so the token goes nowhere else. The token is never printed, written to disk or included in an error.
import { randomUUID } from "node:crypto";
import { realpathSync } from "node:fs";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { basename, join } from "node:path";
import { fileURLToPath } from "node:url";
import { DEFAULT_SKILLS_ROOT, hintBlock, recordPlanCheck, suggestForPlan } from "./jev-suggest.mjs";

export const MAX_REQUEST_TOKENS = 200000;
export const CHARS_PER_TOKEN = 3;
export const EXIT = { ok: 0, usage: 1, tooLarge: 2, service: 3, auth: 4, timeout: 5, network: 6 };
const TERMINAL = new Set(["TASK_STATE_COMPLETED", "TASK_STATE_FAILED", "TASK_STATE_CANCELED"]);

export class PlannerError extends Error {
  constructor(code, message, taskId = null) {
    super(message);
    this.name = "PlannerError";
    this.code = code;
    this.taskId = taskId;
  }
}

/** Same estimate the service uses to refuse oversized requests, so the script can refuse them before sending. */
export function estimateTokens(text) {
  return Math.ceil(text.length / CHARS_PER_TOKEN);
}

export function parseArgs(args) {
  const opts = { task: null, taskFile: null, out: "agent-skill-plan", maxRounds: 2, timeoutMinutes: 20, pollSeconds: 5, resume: null, json: false, help: false, skillsRoot: null, noJev: false };
  for (let i = 0; i < args.length; i += 1) {
    const arg = args[i];
    const value = () => {
      const next = args[i + 1];
      if (next === undefined) throw new PlannerError(EXIT.usage, `${arg} needs a value`);
      i += 1;
      return next;
    };
    switch (arg) {
      case "--task": opts.task = value(); break;
      case "--task-file": opts.taskFile = value(); break;
      case "--out": opts.out = value(); break;
      case "--max-rounds": opts.maxRounds = Number(value()); break;
      case "--timeout-minutes": opts.timeoutMinutes = Number(value()); break;
      case "--poll-seconds": opts.pollSeconds = Number(value()); break;
      case "--resume": opts.resume = value(); break;
      case "--json": opts.json = true; break;
      case "--skills-root": opts.skillsRoot = value(); break;
      case "--no-jev": opts.noJev = true; break;
      case "-h":
      case "--help": opts.help = true; break;
      default: throw new PlannerError(EXIT.usage, `unknown option ${arg}`);
    }
  }
  if (!Number.isInteger(opts.maxRounds) || opts.maxRounds < 1 || opts.maxRounds > 3) throw new PlannerError(EXIT.usage, "--max-rounds must be 1, 2 or 3");
  if (!(opts.timeoutMinutes > 0)) throw new PlannerError(EXIT.usage, "--timeout-minutes must be more than 0");
  if (!(opts.pollSeconds >= 1 && opts.pollSeconds <= 60)) throw new PlannerError(EXIT.usage, "--poll-seconds must be between 1 and 60");
  return opts;
}

/** Checks the request before anything is sent. Returns the trimmed text. */
export function validateTask(text) {
  const trimmed = (text ?? "").trim();
  if (!trimmed) throw new PlannerError(EXIT.usage, "the task is empty. Pass --task, --task-file or pipe the task on stdin");
  const tokens = estimateTokens(trimmed);
  if (tokens > MAX_REQUEST_TOKENS) {
    throw new PlannerError(EXIT.tooLarge, `the task is about ${tokens} tokens; the limit is ${MAX_REQUEST_TOKENS}. Shorten it or split it into two planning requests.`);
  }
  return trimmed;
}

const LOOPBACK_HOST = /^(localhost|127(\.\d{1,3}){3}|\[::1\]|[a-z0-9-]+\.localhost)$/;

/**
 * Checks PLANNER_URL before the bearer token is sent. It must be https. Plain http is allowed only for a
 * loopback host (localhost, 127.x.x.x, [::1] or *.localhost), so the token never travels in clear text to
 * another machine. Embedded credentials, query strings and fragments are refused. Returns the base URL
 * without a trailing slash. The error names the rule, never the URL, so a mistyped secret is not echoed.
 */
export function checkPlannerUrl(raw) {
  let url;
  try {
    url = new URL(raw);
  } catch {
    throw new PlannerError(EXIT.usage, "PLANNER_URL is not a valid URL. Use the planner's base URL, starting with https://. The token was not sent.");
  }
  const loopback = LOOPBACK_HOST.test(url.hostname);
  if (url.protocol !== "https:" && !(url.protocol === "http:" && loopback)) {
    throw new PlannerError(EXIT.usage, "PLANNER_URL must start with https:// (http:// is allowed only for localhost, 127.0.0.1 or [::1]). The token was not sent.");
  }
  if (url.username || url.password) throw new PlannerError(EXIT.usage, "PLANNER_URL must not contain a username or password. Put the token in PLANNER_TOKEN. The token was not sent.");
  if (url.search || url.hash) throw new PlannerError(EXIT.usage, "PLANNER_URL must be a base URL with no query string or fragment. The token was not sent.");
  return url.toString().replace(/\/+$/, "");
}

/** One JSON-RPC call to the service. Errors carry an exit code and never the token. */
export async function rpc({ baseUrl, token, method, params, fetchImpl = fetch }) {
  const url = `${checkPlannerUrl(baseUrl)}/a2a`;
  let response;
  try {
    response = await fetchImpl(url, {
      method: "POST",
      headers: { authorization: `Bearer ${token}`, "content-type": "application/json", "A2A-Version": "1.0" },
      body: JSON.stringify({ jsonrpc: "2.0", id: randomUUID(), method, params }),
      // Redirects are not followed: a redirect could send the bearer token to another address.
      redirect: "manual",
      signal: AbortSignal.timeout(60_000),
    });
  } catch (error) {
    throw new PlannerError(EXIT.network, `could not reach the planner at ${baseUrl} (${error?.name ?? "error"}). Check PLANNER_URL and the network.`);
  }
  if (response.type === "opaqueredirect" || (response.status >= 300 && response.status < 400)) {
    throw new PlannerError(EXIT.usage, "the planner answered with a redirect. The script does not follow redirects, so the token is not sent elsewhere. Set PLANNER_URL to the final address.");
  }
  if (response.status === 401) throw new PlannerError(EXIT.auth, "the planner refused the token (HTTP 401). Check PLANNER_TOKEN.");
  let body;
  try {
    body = await response.json();
  } catch {
    throw new PlannerError(EXIT.service, `the planner returned HTTP ${response.status} without a JSON-RPC body`);
  }
  if (body.error) {
    const reason = Array.isArray(body.error.data) ? body.error.data.find((d) => d && d.reason)?.reason : undefined;
    throw new PlannerError(EXIT.service, `${body.error.message}${reason ? ` (${reason})` : ""}`);
  }
  return body.result;
}

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

/**
 * Submits the task (or resumes an existing one), polls until it reaches a terminal state, and writes the artifacts.
 * Returns a summary. Throws PlannerError with the exit code the caller should use.
 */
export async function planTask({ baseUrl, token, text, opts, outDir, fetchImpl = fetch, log = () => {}, now = Date.now, pause = sleep }) {
  const call = (method, params) => rpc({ baseUrl, token, method, params, fetchImpl });
  let task;
  if (opts.resume) {
    task = await call("GetTask", { id: opts.resume });
    log(`resuming task ${opts.resume}`);
  } else {
    const result = await call("SendMessage", {
      message: { messageId: randomUUID(), role: "ROLE_USER", parts: [{ text }] },
      configuration: { returnImmediately: true, maxRounds: opts.maxRounds },
    });
    task = result.task ?? result;
    log(`task ${task.id} submitted (${opts.maxRounds} review round${opts.maxRounds === 1 ? "" : "s"} allowed)`);
  }
  const taskId = task.id;
  const deadline = now() + opts.timeoutMinutes * 60_000;
  let lastPhase = null;
  while (!TERMINAL.has(task.status?.state)) {
    const phase = task.metadata?.phase ?? null;
    if (phase && phase !== lastPhase) {
      log(`phase: ${phase}`);
      lastPhase = phase;
    }
    if (now() >= deadline) {
      throw new PlannerError(EXIT.timeout, `the plan is still running after ${opts.timeoutMinutes} minutes. Resume later with --resume ${taskId}`, taskId);
    }
    await pause(opts.pollSeconds * 1000);
    task = await call("GetTask", { id: taskId });
  }
  const state = task.status.state;
  if (state === "TASK_STATE_FAILED") {
    const message = task.status.message?.parts?.[0]?.text ?? "the planner failed without a message";
    throw new PlannerError(EXIT.service, `planning failed: ${message}`, taskId);
  }
  if (state === "TASK_STATE_CANCELED") throw new PlannerError(EXIT.service, "the planning task was canceled", taskId);

  await mkdir(outDir, { recursive: true });
  const files = [];
  for (const artifact of task.artifacts ?? []) {
    // The plan markdown is a text part; the plan JSON and the trace are data parts (objects) that are written as JSON.
    const part = (artifact.parts ?? []).find((p) => typeof p.text === "string" || p.data !== undefined);
    if (!part) continue;
    const content = typeof part.text === "string" ? part.text : `${JSON.stringify(part.data, null, 2)}\n`;
    const name = basename(artifact.name ?? `${artifact.artifactId}.txt`);
    const path = join(outDir, name);
    await writeFile(path, content, "utf8");
    files.push(path);
  }
  const planJsonFile = files.find((f) => f.endsWith("agent-skill-plan.json"));
  let confidence = null;
  let openQuestions = [];
  if (planJsonFile) {
    const plan = JSON.parse(await readFile(planJsonFile, "utf8"));
    confidence = plan.confidence ?? null;
    openQuestions = Array.isArray(plan.openQuestions) ? plan.openQuestions : [];
  }
  return { taskId, state, outDir, files, confidence, openQuestions };
}

export const USAGE = `Usage: node plan.mjs (--task "text" | --task-file FILE | --task-file -) [options]

Sends a task to the Agent Skill Planner and writes the plan to disk.

Options:
  --out DIR             folder for the plan files (default: ./agent-skill-plan)
  --max-rounds N        review rounds, 1 to 3 (default: 2)
  --timeout-minutes N   how long to wait before exiting with code 5 (default: 20)
  --poll-seconds N      seconds between status checks, 1 to 60 (default: 5)
  --resume TASK_ID      wait for and save an existing task instead of sending a new one
  --skills-root DIR     skill library Jev ranks for the hint (default: the folder that holds this skill)
  --no-jev              skip the Jev skill suggestion
  --json                print a JSON summary on stdout
  -h, --help            show this help

Environment: PLANNER_URL (base URL of the planner) and PLANNER_TOKEN (caller token).
Optional: JEV_TYPESAFE_API_KEY (enables the Jev suggestion), JEV_MODEL, JEV_BASE_URL.
Exit codes: 0 ok, 1 usage or configuration, 2 task too large, 3 planner failed, 4 token refused,
5 timed out (resume with --resume), 6 planner unreachable.
`;

// stdin is read only when asked for explicitly (--task-file -), so an agent shell never waits on an open pipe.
async function readTask(opts, stdin = process.stdin) {
  if (opts.task !== null) return opts.task;
  if (opts.taskFile === "-") {
    let data = "";
    for await (const chunk of stdin) data += chunk;
    return data;
  }
  if (opts.taskFile !== null) return readFile(opts.taskFile, "utf8");
  throw new PlannerError(EXIT.usage, "no task given. Pass --task \"text\", --task-file FILE, or --task-file - to read stdin");
}

async function main(args, env = process.env) {
  const opts = parseArgs(args);
  if (opts.help) {
    process.stdout.write(USAGE);
    return EXIT.ok;
  }
  const rawUrl = env.PLANNER_URL?.trim();
  const token = env.PLANNER_TOKEN?.trim();
  if (!rawUrl || !token) throw new PlannerError(EXIT.usage, "PLANNER_URL and PLANNER_TOKEN must both be set");
  const baseUrl = checkPlannerUrl(rawUrl);
  const log = (line) => process.stderr.write(`[planner] ${line}\n`);
  const skillsRoot = opts.skillsRoot ?? DEFAULT_SKILLS_ROOT;
  let text = "";
  let suggestion = null;
  if (!opts.resume) {
    text = validateTask(await readTask(opts));
    // Jev ranks the skill library first. Its candidates travel with the task as advisory context. Any Jev failure
    // is recorded in skill-suggestion.json and never stops planning.
    suggestion = opts.noJev
      ? { status: "skipped", reason: "disabled with --no-jev" }
      : await suggestForPlan({ task: text, skillsRoot, env });
    log(`skill suggestion: ${suggestion.status}${suggestion.verdict ? ` (${suggestion.verdict})` : ""}`);
    if (suggestion.hint?.length) {
      const withHint = `${text}\n\n${hintBlock(suggestion.hint)}`;
      if (estimateTokens(withHint) <= MAX_REQUEST_TOKENS) text = withHint;
      else suggestion.hintDropped = "the hint would take the task over the size limit";
    }
    await mkdir(opts.out, { recursive: true });
    await writeFile(join(opts.out, "skill-suggestion.json"), `${JSON.stringify(suggestion, null, 2)}\n`, "utf8");
  }
  const summary = await planTask({ baseUrl, token, text, opts, outDir: opts.out, log });
  try {
    const check = await recordPlanCheck({ outDir: opts.out, skillsRoot });
    if (check) summary.suggestionCheck = check;
  } catch {
    log("could not compare the plan with the Jev suggestion; the plan is saved without that check");
  }
  summary.suggestion = suggestion ? { status: suggestion.status, verdict: suggestion.verdict ?? null, suggested: suggestion.suggested ?? null } : undefined;
  if (opts.json) {
    process.stdout.write(`${JSON.stringify(summary, null, 2)}\n`);
  } else {
    process.stdout.write(`Plan written to ${summary.outDir}\n`);
    for (const file of summary.files) process.stdout.write(`  ${file}\n`);
    process.stdout.write(`confidence: ${summary.confidence ?? "unknown"}\n`);
    if (suggestion) process.stdout.write(`skill suggestion: ${suggestion.status}${suggestion.verdict ? ` (${suggestion.verdict})` : ""}\n`);
    if (summary.openQuestions.length) {
      process.stdout.write("open questions:\n");
      for (const question of summary.openQuestions) process.stdout.write(`  - ${question}\n`);
    }
  }
  return EXIT.ok;
}

// Compare real paths so the script also runs when it is reached through a symlink (the skill install).
const isMain = Boolean(process.argv[1]) && realpathSync(process.argv[1]) === fileURLToPath(import.meta.url);
if (isMain) {
  main(process.argv.slice(2)).then(
    (code) => process.exit(code),
    (error) => {
      const code = error instanceof PlannerError ? error.code : EXIT.service;
      process.stderr.write(`planner: ${error.message}\n`);
      process.exit(code);
    },
  );
}
