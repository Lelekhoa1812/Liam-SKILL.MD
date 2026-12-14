#!/usr/bin/env node
// Live, labelled evaluation of the Jev skill suggestion over this repository's skills folder.
// Reads evals/agent-skill-planner/jev-requests.json, runs suggestForPlan on each request, and reports:
//   wrong load:   covered requests (gold is a skill) where the suggestion is not that skill
//   needless load: uncovered requests (gold null) where any skill is suggested
// It calls the real Jev API, so it needs JEV_TYPESAFE_API_KEY and costs requests. It is not part of npm test.
// Usage: JEV_TYPESAFE_API_KEY=... node evals/agent-skill-planner/jev-eval.mjs [--json out.json]
import { readFile, writeFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { DEFAULT_SKILLS_ROOT, JEV, suggestForPlan } from "../../skills/agent-skill-planner/scripts/jev-suggest.mjs";

const SET = fileURLToPath(new URL("./jev-requests.json", import.meta.url));
// Pass criteria, fixed before the first live run. Cookbook baseline on its own roster: 7.9% wrong, 5.2% needless.
export const PASS = { maxWrongLoad: 0.2, maxNeedlessLoad: 0.2 };

export function score(rows) {
  const covered = rows.filter((r) => r.gold !== null);
  const uncovered = rows.filter((r) => r.gold === null);
  const wrong = covered.filter((r) => r.suggested !== r.gold);
  const needless = uncovered.filter((r) => r.suggested !== null);
  const wrongLoad = covered.length ? wrong.length / covered.length : 0;
  const needlessLoad = uncovered.length ? needless.length / uncovered.length : 0;
  return {
    covered: covered.length,
    uncovered: uncovered.length,
    wrongLoad: Math.round(wrongLoad * 1000) / 1000,
    needlessLoad: Math.round(needlessLoad * 1000) / 1000,
    passes: wrongLoad <= PASS.maxWrongLoad && needlessLoad <= PASS.maxNeedlessLoad,
  };
}

async function main() {
  const apiKey = process.env.JEV_TYPESAFE_API_KEY ?? process.env.TYPESAFE_API_KEY;
  if (!apiKey) {
    process.stderr.write("JEV_TYPESAFE_API_KEY is not set\n");
    process.exit(1);
  }
  const setIdx = process.argv.indexOf("--set");
  const setPath = setIdx !== -1 ? process.argv[setIdx + 1] : SET;
  const { requests } = JSON.parse(await readFile(setPath, "utf8"));
  process.stdout.write(`set: ${setPath.split("/").pop()} (${requests.length} requests)\n`);
  const rows = [];
  for (const item of requests) {
    const result = await suggestForPlan({ task: item.text, skillsRoot: DEFAULT_SKILLS_ROOT, env: process.env });
    rows.push({
      text: item.text,
      gold: item.gold,
      status: result.status,
      verdict: result.verdict ?? null,
      suggested: result.suggested ?? null,
      hint: (result.hint ?? []).map((h) => h.name),
      scores: result.scores ?? null,
      reason: result.reason ?? null,
    });
  }
  const summary = score(rows);
  const failedStatus = rows.filter((r) => r.status !== "ok").length;
  for (const r of rows) {
    const hit = r.gold === null ? (r.suggested === null ? "ok  " : "LOAD") : r.suggested === r.gold ? "ok  " : "MISS";
    const scoreText = r.scores ? `action ${r.scores.action.toFixed(2)} named ${r.scores.named.toFixed(2)}` : r.reason ?? "";
    process.stdout.write(`${hit} gold=${String(r.gold).padEnd(26)} got=${String(r.suggested).padEnd(26)} ${scoreText}  ${r.text.slice(0, 60)}\n`);
  }
  process.stdout.write(`\ncovered ${summary.covered}, wrong load ${(summary.wrongLoad * 100).toFixed(1)}%\n`);
  process.stdout.write(`uncovered ${summary.uncovered}, needless load ${(summary.needlessLoad * 100).toFixed(1)}%\n`);
  process.stdout.write(`requests not ok: ${failedStatus}\n`);
  process.stdout.write(`pass: ${summary.passes && failedStatus === 0 ? "yes" : "no"} (limits ${PASS.maxWrongLoad * 100}% wrong, ${PASS.maxNeedlessLoad * 100}% needless)\n`);
  const jsonIdx = process.argv.indexOf("--json");
  if (jsonIdx !== -1) await writeFile(process.argv[jsonIdx + 1], `${JSON.stringify({ summary, rows, thresholds: JEV, pass: PASS }, null, 2)}\n`, "utf8");
  process.exit(summary.passes && failedStatus === 0 ? 0 : 2);
}

const isMain = process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1];
if (isMain) await main();
