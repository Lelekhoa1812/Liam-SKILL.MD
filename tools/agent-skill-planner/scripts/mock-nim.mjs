// A local stand-in for the NVIDIA NIM chat endpoint, for end-to-end tests. It answers by reading the
// role line in the system prompt and returns valid JSON for that role. It never leaves the machine.
import { createServer } from "node:http";

const PORT = Number(process.env.MOCK_NIM_PORT ?? 8787);
const calls = { total: 0, byRole: {} };
const plan = {
  mission: { build: ["Fix the failing login test and open a pull request"] },
  preserve: ["Public login API"],
  prohibit: ["Do not merge without review"],
  loadout: [
    { skill: "bugfix-with-failing-test", when: "before step S1, when a test fails", stage: "before-start", references: [] },
    { skill: "git-commit-hygiene", when: "before step S3, when committing", stage: "during", references: [] },
  ],
  steps: [
    { id: "S1", title: "Reproduce", skills: ["bugfix-with-failing-test"], dependsOn: [], action: "Write a failing test", gate: "Test fails for the right reason" },
    { id: "S2", title: "Fix", skills: ["bugfix-with-failing-test"], dependsOn: ["S1"], action: "Change the code", gate: "Test passes" },
    { id: "S3", title: "Commit", skills: ["git-commit-hygiene"], dependsOn: ["S2"], action: "Commit cleanly", gate: "No agent trailer in git log" },
  ],
  combinations: [{ skills: ["bugfix-with-failing-test", "git-commit-hygiene"], rule: "fix first, then commit" }],
  rejected: [{ skill: "qa-tester", reason: "a targeted fix needs no broad sweep" }],
  risks: ["Login timing may change"],
  verification: ["npm test"],
  confidence: "high",
  openQuestions: [],
};

function roleOf(system) {
  const m = /ROLE:\s*(Scout|Architect, revising|Architect|Skeptic|Repair)/.exec(system);
  return m ? m[1].split(",")[0].toLowerCase() : "unknown";
}

function answer(role) {
  if (role === "scout") return { requestSummary: "login fix", candidates: [{ skill: "bugfix-with-failing-test", reason: "a test fails" }, { skill: "git-commit-hygiene", reason: "commit" }], referenceRequests: [], unclear: [] };
  if (role === "skeptic") return { verdict: "approve", issues: [], missingSkills: [], unnecessarySkills: [] };
  return plan;
}

createServer((req, res) => {
  if (req.method === "GET" && req.url === "/stats") {
    res.writeHead(200, { "content-type": "application/json" });
    return res.end(JSON.stringify(calls));
  }
  let raw = "";
  req.on("data", (c) => (raw += c));
  req.on("end", () => {
    const body = JSON.parse(raw || "{}");
    const system = body.messages?.[0]?.content ?? "";
    if (system.includes("PLANNER CHAT.")) {
      calls.total += 1;
      calls.byRole.chat = (calls.byRole.chat ?? 0) + 1;
      const last = body.messages?.at(-1)?.content ?? "";
      const reply = /\bready\b|go ahead/i.test(last)
        ? "Ready. The request covers the goal and what done looks like.\n[[READY]]\nAdd a CSV export to the orders table that respects the current filters, streams large files, and has a unit test."
        : "What should the export contain, and what does done look like?";
      const half = Math.ceil(reply.length / 2);
      res.writeHead(200, { "content-type": "text/event-stream" });
      res.write(`data: ${JSON.stringify({ choices: [{ delta: { content: reply.slice(0, half) }, finish_reason: null }] })}\n\n`);
      res.write(`data: ${JSON.stringify({ choices: [{ delta: { content: reply.slice(half) }, finish_reason: null }] })}\n\n`);
      res.write(`data: ${JSON.stringify({ choices: [{ delta: {}, finish_reason: "stop" }] })}\n\n`);
      res.end("data: [DONE]\n\n");
      return;
    }
    const role = roleOf(system);
    calls.total += 1;
    calls.byRole[role] = (calls.byRole[role] ?? 0) + 1;
    const text = JSON.stringify(answer(role));
    res.writeHead(200, { "content-type": "text/event-stream" });
    res.write(`data: ${JSON.stringify({ choices: [{ delta: { content: text }, finish_reason: null }] })}\n\n`);
    res.write(`data: ${JSON.stringify({ choices: [{ delta: {}, finish_reason: "stop" }] })}\n\n`);
    res.end("data: [DONE]\n\n");
  });
}).listen(PORT, "127.0.0.1", () => console.log(`mock NIM on http://127.0.0.1:${PORT}`));
