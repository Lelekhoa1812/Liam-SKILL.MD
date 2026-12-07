// Test doubles: a scripted stand-in for the NIM agents, and helpers to build valid plans from real catalogue names.

import { knowledge } from "../knowledge";
import type { AgentCall, AgentReply } from "../nim/agent";
import type { Plan } from "../plan";

export const REAL = {
  bugfix: "bugfix-with-failing-test",
  qa: "qa-tester",
  commit: "git-commit-hygiene",
};

export function realReference(skill: string): string {
  const found = knowledge.skills.find((s) => s.name === skill)?.references[0];
  if (!found) throw new Error(`no reference in ${skill}`);
  return `${skill}/${found.path}`;
}

export function validPlanJson(overrides: Partial<Record<string, unknown>> = {}): string {
  const plan = {
    mission: { build: ["Fix the failing login test and open a pull request"] },
    preserve: ["Public login API"],
    prohibit: ["Do not merge without review"],
    loadout: [
      { skill: REAL.bugfix, when: "before step S1, when a test fails", stage: "before-start", references: [] },
      { skill: REAL.commit, when: "before step S3, when committing", stage: "during", references: [] },
    ],
    steps: [
      { id: "S1", title: "Reproduce", skills: [REAL.bugfix], dependsOn: [], action: "Write a failing test for the login bug", gate: "Test fails for the right reason" },
      { id: "S2", title: "Fix", skills: [REAL.bugfix], dependsOn: ["S1"], action: "Change the login code", gate: "Test passes and the suite is green" },
      { id: "S3", title: "Commit", skills: [REAL.commit], dependsOn: ["S2"], action: "Commit with a clean message", gate: "git log shows no agent trailer" },
    ],
    combinations: [{ skills: [REAL.bugfix, REAL.commit], rule: "bugfix first, then commit hygiene" }],
    rejected: [{ skill: REAL.qa, reason: "a targeted fix does not need a broad sweep" }],
    risks: ["The fix may change login timing"],
    verification: ["npm test"],
    confidence: "high",
    openQuestions: [],
    ...overrides,
  };
  return JSON.stringify(plan);
}

export function scoutJson(candidates: string[] = [REAL.bugfix, REAL.commit]): string {
  return JSON.stringify({
    requestSummary: "Fix a login bug and commit it",
    candidates: candidates.map((skill) => ({ skill, reason: "matches the request" })),
    referenceRequests: [realReference("qa-tester")],
    unclear: [],
  });
}

export function critiqueJson(kind: "approve" | "blocker" | "major"): string {
  if (kind === "approve") return JSON.stringify({ verdict: "approve", issues: [], missingSkills: [], unnecessarySkills: [] });
  const severity = kind === "blocker" ? "blocker" : "major";
  return JSON.stringify({
    verdict: "revise",
    issues: [{ severity, area: "gates", problem: "gate is not checkable", fix: "name the command" }],
    missingSkills: [],
    unnecessarySkills: [],
  });
}

export type Script = {
  scout?: (n: number) => string;
  architect?: (n: number) => string;
  skeptic?: (n: number) => string;
  repair?: (n: number) => string;
  /** Throw for a role on a given call number, to simulate an upstream outage. */
  fail?: Partial<Record<string, (n: number) => Error | null>>;
  /** Run before a role answers, for cancellation tests. */
  before?: (role: string, n: number) => Promise<void> | void;
};

export class FakeAgent {
  readonly calls: { role: string; n: number }[] = [];
  private counts = new Map<string, number>();
  constructor(private readonly script: Script = {}) {}

  count(role: string): number {
    return this.counts.get(role) ?? 0;
  }

  readonly fn = async (call: AgentCall): Promise<AgentReply> => {
    const n = (this.counts.get(call.role) ?? 0) + 1;
    this.counts.set(call.role, n);
    this.calls.push({ role: call.role, n });
    await this.script.before?.(call.role, n);
    const err = this.script.fail?.[call.role]?.(n);
    if (err) throw err;
    const pick = (this.script as Record<string, ((n: number) => string) | undefined>)[call.role];
    const text = pick ? pick(n) : defaultFor(call.role);
    return { text, model: "fake/nim", finish: "stop", ms: 1 };
  };
}

function defaultFor(role: string): string {
  if (role === "scout") return scoutJson();
  if (role === "architect") return validPlanJson();
  if (role === "skeptic") return critiqueJson("approve");
  if (role === "repair") return validPlanJson();
  return "{}";
}

export function planFromJson(text: string): Plan {
  return JSON.parse(text) as Plan;
}
