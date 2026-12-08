// Tests for skills/agent-skill-planner/scripts/plan.mjs. Run with: node --test evals/agent-skill-planner/plan.test.mjs
// A local fake A2A planner stands in for the live service, so the tests need no network access or API keys.
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { mkdtemp, readFile, rm, stat, symlink, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { after, describe, test } from "node:test";
import {
  EXIT,
  MAX_REQUEST_TOKENS,
  PlannerError,
  checkPlannerUrl,
  estimateTokens,
  parseArgs,
  planTask,
  rpc,
  validateTask,
} from "../../skills/agent-skill-planner/scripts/plan.mjs";

const SCRIPT = fileURLToPath(new URL("../../skills/agent-skill-planner/scripts/plan.mjs", import.meta.url));
const TOKEN = "caller-token-for-tests-only-0000";
const WRONG_TOKEN = "wrong-caller-token-for-tests-0000";
const TASK_TEXT = "Plan how to move the billing module behind a feature flag. Constraints: no schema change. Done when the tests pass.";
const root = await mkdtemp(join(tmpdir(), "planner-test-"));
after(() => rm(root, { recursive: true, force: true }));
let caseNumber = 0;
const caseDir = () => join(root, `case-${(caseNumber += 1)}`);
const exists = (path) => stat(path).then(() => true, () => false);
const noPause = async () => {};
const baseOpts = (overrides = {}) => ({ ...parseArgs([]), pollSeconds: 1, ...overrides });

function artifactsFor() {
  return [
    { artifactId: "a1", name: "agent-skill-plan.md", description: "The plan", parts: [{ text: "# Plan\n\n- load billing-skill at step 1\n", mediaType: "text/markdown" }] },
    { artifactId: "a2", name: "agent-skill-plan.json", description: "Structured plan", parts: [{ data: { confidence: "medium", openQuestions: ["Which branch is the release branch?"] }, mediaType: "application/json" }] },
    { artifactId: "a3", name: "trace.json", description: "Trace", parts: [{ data: { rounds: 1 }, mediaType: "application/json" }] },
    { artifactId: "a4", name: "../escape.md", description: "hostile name", parts: [{ text: "must stay inside the output folder", mediaType: "text/markdown" }] },
  ];
}

// A fake A2A planner. Options choose how many polls a task takes and how it ends.
async function startFakePlanner({ pollsBeforeDone = 1, finalState = "TASK_STATE_COMPLETED", token = TOKEN } = {}) {
  const calls = { http: 0, sent: [], polls: 0 };
  const tasks = new Map();
  let seq = 0;
  const reply = (res, status, body) => {
    res.writeHead(status, { "content-type": "application/json" });
    res.end(JSON.stringify(body));
  };
  const snapshot = (task) => JSON.parse(JSON.stringify({ id: task.id, status: task.status, metadata: task.metadata, artifacts: task.artifacts }));
  const server = createServer((req, res) => {
    let raw = "";
    req.on("data", (chunk) => { raw += chunk; });
    req.on("end", () => {
      calls.http += 1;
      if (req.method !== "POST" || req.url !== "/a2a") return reply(res, 404, { error: "not found" });
      if (req.headers.authorization !== `Bearer ${token}`) return reply(res, 401, { error: "unauthorized" });
      const rpcBody = JSON.parse(raw);
      if (rpcBody.method === "SendMessage") {
        calls.sent.push(rpcBody.params);
        seq += 1;
        const task = { id: `task-${seq}`, polls: 0, status: { state: "TASK_STATE_WORKING" }, metadata: { phase: "scout" }, artifacts: [] };
        tasks.set(task.id, task);
        return reply(res, 200, { jsonrpc: "2.0", id: rpcBody.id, result: { task: snapshot(task) } });
      }
      if (rpcBody.method === "GetTask") {
        calls.polls += 1;
        const task = tasks.get(rpcBody.params?.id);
        if (!task) {
          return reply(res, 200, { jsonrpc: "2.0", id: rpcBody.id, error: { code: -32001, message: "task not found", data: [{ "@type": "type.googleapis.com/google.rpc.ErrorInfo", reason: "TASK_NOT_FOUND", domain: "a2a-protocol.org" }] } });
        }
        task.polls += 1;
        if (task.polls >= pollsBeforeDone) {
          task.status = finalState === "TASK_STATE_FAILED"
            ? { state: finalState, message: { role: "ROLE_AGENT", parts: [{ text: "PLAN_FAILED: the skeptic could not be reached" }] } }
            : { state: finalState };
          task.metadata = { phase: "done" };
          if (finalState === "TASK_STATE_COMPLETED") task.artifacts = artifactsFor();
        } else {
          task.metadata = { phase: "skeptic" };
        }
        return reply(res, 200, { jsonrpc: "2.0", id: rpcBody.id, result: snapshot(task) });
      }
      return reply(res, 200, { jsonrpc: "2.0", id: rpcBody.id, error: { code: -32601, message: "method not found" } });
    });
  });
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  const { port } = server.address();
  return {
    baseUrl: `http://127.0.0.1:${port}`,
    calls,
    close: () => new Promise((resolve) => server.close(resolve)),
  };
}

async function withPlanner(options, fn) {
  const planner = await startFakePlanner(options);
  try {
    return await fn(planner);
  } finally {
    await planner.close();
  }
}

function runScript(scriptPath, args, { env = {}, stdin = "" } = {}) {
  return new Promise((resolve, reject) => {
    const child = spawn(process.execPath, [scriptPath, ...args], {
      env: { PATH: process.env.PATH, HOME: process.env.HOME, ...env },
      stdio: ["pipe", "pipe", "pipe"],
    });
    let stdout = "";
    let stderr = "";
    child.stdout.on("data", (chunk) => { stdout += chunk; });
    child.stderr.on("data", (chunk) => { stderr += chunk; });
    child.on("error", reject);
    child.on("close", (code) => resolve({ code, stdout, stderr }));
    child.stdin.end(stdin);
  });
}

const runCli = (args, options) => runScript(SCRIPT, args, options);

describe("argument parsing", () => {
  test("defaults match the documented values", () => {
    const opts = parseArgs([]);
    assert.equal(opts.maxRounds, 2);
    assert.equal(opts.timeoutMinutes, 20);
    assert.equal(opts.pollSeconds, 5);
    assert.equal(opts.out, "agent-skill-plan");
    assert.equal(opts.json, false);
  });

  test("reads every option", () => {
    const opts = parseArgs(["--task", "x", "--max-rounds", "3", "--out", "o", "--json", "--poll-seconds", "2", "--timeout-minutes", "5", "--resume", "task-1"]);
    assert.equal(opts.task, "x");
    assert.equal(opts.maxRounds, 3);
    assert.equal(opts.out, "o");
    assert.equal(opts.json, true);
    assert.equal(opts.pollSeconds, 2);
    assert.equal(opts.timeoutMinutes, 5);
    assert.equal(opts.resume, "task-1");
  });

  test("rejects rounds outside 1 to 3", () => {
    for (const value of ["0", "4", "2.5", "many"]) {
      assert.throws(() => parseArgs(["--max-rounds", value]), (e) => e instanceof PlannerError && e.code === EXIT.usage, value);
    }
  });

  test("rejects a missing value, an unknown option and out-of-range polling", () => {
    assert.throws(() => parseArgs(["--task"]), (e) => e.code === EXIT.usage);
    assert.throws(() => parseArgs(["--bogus"]), (e) => e.code === EXIT.usage);
    assert.throws(() => parseArgs(["--poll-seconds", "0"]), (e) => e.code === EXIT.usage);
    assert.throws(() => parseArgs(["--poll-seconds", "61"]), (e) => e.code === EXIT.usage);
    assert.throws(() => parseArgs(["--timeout-minutes", "0"]), (e) => e.code === EXIT.usage);
  });
});

describe("task size limit", () => {
  test("estimates tokens as characters divided by three, rounded up", () => {
    assert.equal(estimateTokens(""), 0);
    assert.equal(estimateTokens("abc"), 1);
    assert.equal(estimateTokens("abcd"), 2);
  });

  test("refuses empty and whitespace-only tasks", () => {
    for (const text of ["", "   \n\t", undefined, null]) {
      assert.throws(() => validateTask(text), (e) => e.code === EXIT.usage);
    }
  });

  test("accepts a task at exactly the limit and refuses one character more", () => {
    const atLimit = "a".repeat(MAX_REQUEST_TOKENS * 3);
    assert.equal(validateTask(atLimit), atLimit);
    const over = "a".repeat(MAX_REQUEST_TOKENS * 3 + 1);
    assert.throws(() => validateTask(over), (e) => e instanceof PlannerError && e.code === EXIT.tooLarge && e.message.includes(String(MAX_REQUEST_TOKENS + 1)));
  });

  test("trims surrounding whitespace before sending", () => {
    assert.equal(validateTask("  plan this \n"), "plan this");
  });
});

describe("JSON-RPC client", () => {
  test("posts to /a2a with the bearer token and A2A-Version header", async () => {
    const seen = [];
    const fetchImpl = async (url, init) => {
      seen.push({ url, init });
      return Response.json({ jsonrpc: "2.0", id: "x", result: { ok: true } });
    };
    const result = await rpc({ baseUrl: "https://planner.example/", token: TOKEN, method: "GetTask", params: { id: "t" }, fetchImpl });
    assert.deepEqual(result, { ok: true });
    assert.equal(seen[0].url, "https://planner.example/a2a");
    assert.equal(seen[0].init.method, "POST");
    assert.equal(seen[0].init.headers.authorization, `Bearer ${TOKEN}`);
    assert.equal(seen[0].init.headers["A2A-Version"], "1.0");
    const body = JSON.parse(seen[0].init.body);
    assert.equal(body.jsonrpc, "2.0");
    assert.equal(body.method, "GetTask");
    assert.deepEqual(body.params, { id: "t" });
  });

  test("maps a 401 to the token-refused exit code without echoing the token", async () => {
    const fetchImpl = async () => new Response("{}", { status: 401 });
    await assert.rejects(rpc({ baseUrl: "https://p.example", token: TOKEN, method: "GetTask", params: {}, fetchImpl }), (e) => {
      assert.equal(e.code, EXIT.auth);
      assert.ok(!e.message.includes(TOKEN));
      return true;
    });
  });

  test("maps a JSON-RPC error to the service exit code and keeps its reason", async () => {
    const fetchImpl = async () => Response.json({ jsonrpc: "2.0", id: "x", error: { code: -32001, message: "task not found", data: [{ reason: "TASK_NOT_FOUND" }] } });
    await assert.rejects(rpc({ baseUrl: "https://p.example", token: TOKEN, method: "GetTask", params: {}, fetchImpl }), (e) => {
      assert.equal(e.code, EXIT.service);
      assert.equal(e.message, "task not found (TASK_NOT_FOUND)");
      return true;
    });
  });

  test("maps a network failure to the unreachable exit code without echoing the token", async () => {
    const fetchImpl = async () => { throw new TypeError("fetch failed"); };
    await assert.rejects(rpc({ baseUrl: "https://p.example", token: TOKEN, method: "GetTask", params: {}, fetchImpl }), (e) => {
      assert.equal(e.code, EXIT.network);
      assert.ok(!e.message.includes(TOKEN));
      return true;
    });
  });

  test("treats a non-JSON response as a service error", async () => {
    const fetchImpl = async () => new Response("<html>gateway</html>", { status: 502 });
    await assert.rejects(rpc({ baseUrl: "https://p.example", token: TOKEN, method: "GetTask", params: {}, fetchImpl }), (e) => e.code === EXIT.service);
  });
});

describe("planner URL and token safety", () => {
  test("accepts https base URLs and http only for loopback hosts, trimming the trailing slash", () => {
    assert.equal(checkPlannerUrl("https://planner.example/"), "https://planner.example");
    assert.equal(checkPlannerUrl("https://planner.example/base/"), "https://planner.example/base");
    assert.equal(checkPlannerUrl("http://localhost:8080"), "http://localhost:8080");
    assert.equal(checkPlannerUrl("http://127.0.0.1:9"), "http://127.0.0.1:9");
    assert.equal(checkPlannerUrl("http://[::1]:9"), "http://[::1]:9");
    assert.equal(checkPlannerUrl("http://app.localhost:3000"), "http://app.localhost:3000");
  });

  test("refuses http to any non-loopback host, including private addresses", () => {
    for (const url of ["http://planner.example", "http://10.0.0.5:8080", "http://192.168.1.20", "http://localhost.example.com"]) {
      assert.throws(() => checkPlannerUrl(url), (e) => e.code === EXIT.usage && /https:\/\//.test(e.message), url);
    }
  });

  test("refuses other schemes, bare hosts, embedded credentials and query strings", () => {
    for (const url of ["ftp://planner.example", "javascript:alert(1)", "planner.example", "https://user:pw@192.0.2.10", "https://planner.example/?key=1"]) {
      assert.throws(() => checkPlannerUrl(url), (e) => e.code === EXIT.usage, url);
    }
  });

  test("rpc refuses an http URL before any request is made, and the token is not in the error", async () => {
    let calls = 0;
    const fetchImpl = async () => { calls += 1; return Response.json({ jsonrpc: "2.0", id: "x", result: {} }); };
    await assert.rejects(rpc({ baseUrl: "http://planner.example", token: TOKEN, method: "GetTask", params: {}, fetchImpl }), (e) => {
      assert.equal(e.code, EXIT.usage);
      assert.ok(!e.message.includes(TOKEN));
      return true;
    });
    assert.equal(calls, 0);
  });

  test("rpc does not follow a redirect, so the token is never sent to the redirect target", async () => {
    const seen = [];
    const fetchImpl = async (url, init) => {
      seen.push({ url, redirect: init.redirect });
      return new Response(null, { status: 302, headers: { location: "https://elsewhere.example/a2a" } });
    };
    await assert.rejects(rpc({ baseUrl: "https://planner.example", token: TOKEN, method: "GetTask", params: {}, fetchImpl }), (e) => {
      assert.equal(e.code, EXIT.usage);
      assert.ok(!e.message.includes(TOKEN));
      return true;
    });
    assert.equal(seen.length, 1);
    assert.equal(seen[0].redirect, "manual");
  });

  test("the command line refuses a plain http PLANNER_URL before reading the task or contacting anyone", async () => {
    const result = await runCli(["--task", TASK_TEXT, "--out", caseDir()], { env: { PLANNER_URL: "http://planner.example", PLANNER_TOKEN: TOKEN } });
    assert.equal(result.code, EXIT.usage);
    assert.match(result.stderr, /must start with https:\/\//);
    assert.ok(!result.stderr.includes(TOKEN));
  });
});

describe("planTask against a fake planner", () => {
  test("submits the task, polls to completion and writes the artifacts inside the output folder", async () => {
    await withPlanner({ pollsBeforeDone: 2 }, async (planner) => {
      const outDir = caseDir();
      const logs = [];
      const summary = await planTask({ baseUrl: planner.baseUrl, token: TOKEN, text: TASK_TEXT, opts: baseOpts({ maxRounds: 2 }), outDir, log: (line) => logs.push(line), pause: noPause });

      assert.equal(summary.state, "TASK_STATE_COMPLETED");
      assert.equal(summary.taskId, "task-1");
      assert.equal(summary.confidence, "medium");
      assert.deepEqual(summary.openQuestions, ["Which branch is the release branch?"]);
      assert.equal(planner.calls.sent.length, 1);
      assert.deepEqual(planner.calls.sent[0].configuration, { returnImmediately: true, maxRounds: 2 });
      assert.equal(planner.calls.sent[0].message.role, "ROLE_USER");
      assert.equal(planner.calls.sent[0].message.parts[0].text, TASK_TEXT);
      assert.equal(planner.calls.polls, 2);
      assert.equal(await readFile(join(outDir, "agent-skill-plan.md"), "utf8"), "# Plan\n\n- load billing-skill at step 1\n");
      assert.equal(await exists(join(outDir, "trace.json")), true);
      assert.deepEqual(JSON.parse(await readFile(join(outDir, "agent-skill-plan.json"), "utf8")), { confidence: "medium", openQuestions: ["Which branch is the release branch?"] });
      assert.deepEqual(JSON.parse(await readFile(join(outDir, "trace.json"), "utf8")), { rounds: 1 });
      assert.equal(await exists(join(outDir, "escape.md")), true, "a hostile artifact name is reduced to its base name");
      assert.equal(await exists(join(root, "escape.md")), false, "nothing is written outside the output folder");
      assert.ok(logs.includes("phase: scout"));
      assert.ok(logs.includes("phase: skeptic"));
      assert.ok(!logs.join("\n").includes(TOKEN), "logs never contain the token");
    });
  });

  test("a failed plan raises the planner's message with the service exit code", async () => {
    await withPlanner({ finalState: "TASK_STATE_FAILED" }, async (planner) => {
      await assert.rejects(
        planTask({ baseUrl: planner.baseUrl, token: TOKEN, text: TASK_TEXT, opts: baseOpts(), outDir: caseDir(), pause: noPause }),
        (e) => e instanceof PlannerError && e.code === EXIT.service && e.taskId === "task-1" && e.message.includes("PLAN_FAILED"),
      );
    });
  });

  test("a canceled plan is reported as canceled", async () => {
    await withPlanner({ finalState: "TASK_STATE_CANCELED" }, async (planner) => {
      await assert.rejects(
        planTask({ baseUrl: planner.baseUrl, token: TOKEN, text: TASK_TEXT, opts: baseOpts(), outDir: caseDir(), pause: noPause }),
        (e) => e.code === EXIT.service && e.message.includes("canceled"),
      );
    });
  });

  test("a timeout keeps the task id and the resume command, and resume finishes the same task", async () => {
    await withPlanner({ pollsBeforeDone: 1 }, async (planner) => {
      const clock = [0, 120_000];
      const now = () => clock.shift() ?? 120_000;
      await assert.rejects(
        planTask({ baseUrl: planner.baseUrl, token: TOKEN, text: TASK_TEXT, opts: baseOpts({ timeoutMinutes: 1 }), outDir: caseDir(), now, pause: noPause }),
        (e) => e.code === EXIT.timeout && e.taskId === "task-1" && e.message.includes("--resume task-1"),
      );
      assert.equal(planner.calls.sent.length, 1);

      const outDir = caseDir();
      const summary = await planTask({ baseUrl: planner.baseUrl, token: TOKEN, text: "", opts: baseOpts({ resume: "task-1" }), outDir, pause: noPause });
      assert.equal(summary.taskId, "task-1");
      assert.equal(summary.state, "TASK_STATE_COMPLETED");
      assert.equal(planner.calls.sent.length, 1, "resume must not submit a second task");
      assert.equal(await exists(join(outDir, "agent-skill-plan.json")), true);
    });
  });

  test("resuming an unknown task reports the planner's reason", async () => {
    await withPlanner({}, async (planner) => {
      await assert.rejects(
        planTask({ baseUrl: planner.baseUrl, token: TOKEN, text: "", opts: baseOpts({ resume: "task-404" }), outDir: caseDir(), pause: noPause }),
        (e) => e.code === EXIT.service && e.message === "task not found (TASK_NOT_FOUND)",
      );
    });
  });

  test("a rejected token surfaces as the token-refused exit code", async () => {
    await withPlanner({ token: "some-other-token-entirely-0000" }, async (planner) => {
      await assert.rejects(
        planTask({ baseUrl: planner.baseUrl, token: TOKEN, text: TASK_TEXT, opts: baseOpts(), outDir: caseDir(), pause: noPause }),
        (e) => e.code === EXIT.auth && !e.message.includes(TOKEN),
      );
    });
  });
});

describe("command line", () => {
  test("--help works without any planner configuration", async () => {
    const result = await runCli(["--help"]);
    assert.equal(result.code, EXIT.ok);
    assert.match(result.stdout, /Usage: node plan\.mjs/);
  });

  test("refuses to run without PLANNER_URL and PLANNER_TOKEN", async () => {
    const result = await runCli(["--task", TASK_TEXT]);
    assert.equal(result.code, EXIT.usage);
    assert.match(result.stderr, /PLANNER_URL and PLANNER_TOKEN must both be set/);
  });

  test("exits at once when no task is given, without waiting on stdin", async () => {
    const result = await runCli([], { env: { PLANNER_URL: "http://127.0.0.1:9", PLANNER_TOKEN: TOKEN } });
    assert.equal(result.code, EXIT.usage);
    assert.match(result.stderr, /no task given/);
  });

  test("refuses an oversized task before contacting the planner", async () => {
    await withPlanner({}, async (planner) => {
      const file = join(root, "too-long.md");
      await writeFile(file, "a".repeat(MAX_REQUEST_TOKENS * 3 + 3), "utf8");
      const result = await runCli(["--task-file", file], { env: { PLANNER_URL: planner.baseUrl, PLANNER_TOKEN: TOKEN } });
      assert.equal(result.code, EXIT.tooLarge);
      assert.match(result.stderr, /limit is 200000/);
      assert.equal(planner.calls.http, 0, "no request reaches the planner");
    });
  });

  test("reads the task from stdin with --task-file -, writes the plan and never prints the token", async () => {
    await withPlanner({}, async (planner) => {
      const outDir = caseDir();
      const result = await runCli(["--task-file", "-", "--out", outDir, "--poll-seconds", "1"], {
        env: { PLANNER_URL: planner.baseUrl, PLANNER_TOKEN: TOKEN },
        stdin: `${TASK_TEXT}\n`,
      });
      assert.equal(result.code, EXIT.ok, result.stderr);
      assert.equal(planner.calls.sent[0].message.parts[0].text, TASK_TEXT);
      assert.match(result.stdout, /confidence: medium/);
      assert.match(result.stdout, /Which branch is the release branch\?/);
      assert.equal(await exists(join(outDir, "agent-skill-plan.md")), true);
      assert.ok(!result.stdout.includes(TOKEN) && !result.stderr.includes(TOKEN), "token must not be printed");
    });
  });

  test("--json prints a machine-readable summary", async () => {
    await withPlanner({}, async (planner) => {
      const result = await runCli(["--task", TASK_TEXT, "--out", caseDir(), "--json", "--poll-seconds", "1"], {
        env: { PLANNER_URL: planner.baseUrl, PLANNER_TOKEN: TOKEN },
      });
      assert.equal(result.code, EXIT.ok, result.stderr);
      const summary = JSON.parse(result.stdout);
      assert.equal(summary.taskId, "task-1");
      assert.equal(summary.confidence, "medium");
    });
  });

  test("a refused token exits with code 4 and does not echo the value", async () => {
    await withPlanner({}, async (planner) => {
      const result = await runCli(["--task", TASK_TEXT, "--out", caseDir()], {
        env: { PLANNER_URL: planner.baseUrl, PLANNER_TOKEN: WRONG_TOKEN },
      });
      assert.equal(result.code, EXIT.auth);
      assert.match(result.stderr, /refused the token/);
      assert.ok(!result.stderr.includes(WRONG_TOKEN) && !result.stdout.includes(WRONG_TOKEN));
    });
  });

  test("an unreachable planner exits with code 6", async () => {
    const closed = await startFakePlanner();
    const url = closed.baseUrl;
    await closed.close();
    const result = await runCli(["--task", TASK_TEXT, "--out", caseDir()], { env: { PLANNER_URL: url, PLANNER_TOKEN: TOKEN } });
    assert.equal(result.code, EXIT.network);
    assert.match(result.stderr, /could not reach the planner/);
    assert.ok(!result.stderr.includes(TOKEN));
  });

  test("runs correctly when invoked through a symlink, as the skill install does", async () => {
    const link = join(root, "linked-plan.mjs");
    await symlink(SCRIPT, link);
    const result = await runScript(link, ["--help"]);
    assert.equal(result.code, EXIT.ok);
    assert.match(result.stdout, /Usage: node plan\.mjs/);
  });
});
