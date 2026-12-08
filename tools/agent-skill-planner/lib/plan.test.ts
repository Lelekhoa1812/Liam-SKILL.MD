import { describe, expect, it } from "vitest";
import { executionWaves, hasCycle, normalisePlan, parseJsonReply, renderA2aPlan, validatePlan, type Plan } from "./plan";

const SKILLS = new Set(["qa-tester", "bugfix-with-failing-test", "git-commit-hygiene"]);
const REFS = new Set(["qa-tester/references/a.md"]);

function basePlan(overrides: Partial<Plan> = {}): Plan {
  return normalisePlan({
    mission: { build: ["Fix the failing login test"] },
    preserve: ["Public API"],
    prohibit: ["Do not merge"],
    loadout: [{ skill: "bugfix-with-failing-test", when: "at step S1", stage: "before-start", references: [] }],
    steps: [
      { id: "S1", title: "Reproduce", skills: ["bugfix-with-failing-test"], dependsOn: [], action: "write failing test", gate: "test fails for the right reason" },
      { id: "S2", title: "Fix", skills: ["bugfix-with-failing-test"], dependsOn: ["S1"], action: "change code", gate: "test passes" },
    ],
    combinations: [],
    rejected: [{ skill: "qa-tester", reason: "not a sweep" }],
    risks: [],
    verification: ["npm test"],
    confidence: "high",
    openQuestions: [],
    ...overrides,
  });
}

describe("parseJsonReply", () => {
  it("reads JSON from a fenced block with prose around it", () => {
    expect(parseJsonReply('Here you go:\n```json\n{"a": 1}\n```\nThanks')).toEqual({ a: 1 });
  });
  it("throws when no JSON object is present", () => {
    expect(() => parseJsonReply("no json here")).toThrow();
  });
});

describe("normalisePlan", () => {
  it("never invents content for missing parts", () => {
    const plan = normalisePlan({});
    expect(plan.steps).toEqual([]);
    expect(plan.loadout).toEqual([]);
    expect(plan.confidence).toBe("medium");
  });
  it("accepts snake_case depends_on and open_questions from the model", () => {
    const plan = normalisePlan({ steps: [{ id: "S2", dependsOn: ["S1"] }, { id: "S3", depends_on: ["S2"] }], open_questions: ["q"] });
    expect(plan.steps[1].dependsOn).toEqual(["S2"]);
    expect(plan.openQuestions).toEqual(["q"]);
  });
  it("coerces unknown load stages to during", () => {
    const plan = normalisePlan({ loadout: [{ skill: "qa-tester", when: "x", stage: "whenever" }] });
    expect(plan.loadout[0].stage).toBe("during");
  });
});

describe("validatePlan", () => {
  it("accepts a well-formed plan", () => {
    expect(validatePlan(basePlan(), SKILLS, REFS)).toEqual([]);
  });
  it("rejects skills that are not in the knowledge bundle", () => {
    const plan = basePlan({ loadout: [{ skill: "made-up-skill", when: "always", stage: "during", references: [] }] });
    const issues = validatePlan(plan, SKILLS, REFS);
    expect(issues.some((i) => i.message.includes("made-up-skill"))).toBe(true);
  });
  it("rejects unknown reference paths", () => {
    const plan = basePlan({ loadout: [{ skill: "qa-tester", when: "x", stage: "during", references: ["qa-tester/references/zzz.md"] }] });
    expect(validatePlan(plan, SKILLS, REFS).some((i) => i.message.includes("zzz.md"))).toBe(true);
  });
  it("rejects dependencies on missing steps and self-dependencies", () => {
    const plan = basePlan();
    plan.steps[0].dependsOn = ["S9", "S1"];
    const messages = validatePlan(plan, SKILLS, REFS).map((i) => i.message);
    expect(messages).toContain('unknown step "S9"');
    expect(messages).toContain("step depends on itself");
  });
  it("rejects cycles", () => {
    const plan = basePlan();
    plan.steps[0].dependsOn = ["S2"];
    expect(validatePlan(plan, SKILLS, REFS).some((i) => i.message.includes("cycle"))).toBe(true);
  });
  it("requires gates, titles and a mission", () => {
    const plan = basePlan({ mission: { build: [] } });
    plan.steps[0].gate = "";
    plan.steps[1].title = "";
    const messages = validatePlan(plan, SKILLS, REFS).map((i) => i.message);
    expect(messages).toContain("must state what is to be built");
    expect(messages).toContain("step needs an objective gate");
    expect(messages).toContain("step needs a title");
  });
  it("rejects duplicate step ids", () => {
    const plan = basePlan();
    plan.steps[1].id = "S1";
    expect(validatePlan(plan, SKILLS, REFS).some((i) => i.message.includes("duplicate"))).toBe(true);
  });
});

describe("executionWaves", () => {
  it("groups independent steps into the same parallel wave", () => {
    const plan = basePlan();
    plan.steps = [
      { id: "A", title: "a", skills: [], dependsOn: [], action: "", gate: "g" },
      { id: "B", title: "b", skills: [], dependsOn: [], action: "", gate: "g" },
      { id: "C", title: "c", skills: [], dependsOn: ["A", "B"], action: "", gate: "g" },
    ];
    expect(executionWaves(plan.steps)).toEqual([["A", "B"], ["C"]]);
  });
  it("detects cycles", () => {
    const steps = [
      { id: "A", title: "a", skills: [], dependsOn: ["B"], action: "", gate: "g" },
      { id: "B", title: "b", skills: [], dependsOn: ["A"], action: "", gate: "g" },
    ];
    expect(hasCycle(steps)).toBe(true);
    expect(hasCycle([steps[0]])).toBe(false);
  });
});

describe("renderA2aPlan", () => {
  it("renders the A2A plan sections in order", () => {
    const md = renderA2aPlan(basePlan(), { knowledgeVersion: "abc", sessionId: "s1" });
    const order = ["mission:", "### 0. Execution directive", "### 1. Skill loadout", "### 2. Step plan", "### 3. Combination rules", "### 4. Verification", "### 5. Rejected skills", "### 6. Risks"];
    let last = -1;
    for (const marker of order) {
      const at = md.indexOf(marker);
      expect(at).toBeGreaterThan(last);
      last = at;
    }
    expect(md).toContain("Wave 1");
    expect(md).toContain("Wave 2");
  });
});

describe("intake gating", () => {
  const gated = (steps: Plan["steps"]) => basePlan({ loadout: [{ skill: "qa-tester", when: "S1", stage: "before-start", references: [] }], steps });
  const intake = { id: "S1", title: "QA intake & authorisation", skills: ["qa-tester"], dependsOn: [], action: "confirm owner and scope; write auth.md", gate: "auth.md exists" };

  it("rejects a test step that does not depend on the intake step", () => {
    const plan = gated([
      intake,
      { id: "S2", title: "Write tests", skills: [], dependsOn: [], action: "write the test file", gate: "tests fail" },
    ]);
    const issues = validatePlan(plan, SKILLS, REFS);
    expect(issues.some((i) => i.path === "steps[1].dependsOn" && i.message.includes("qa-tester"))).toBe(true);
  });

  it("accepts a test step that depends on the intake step through another step", () => {
    const plan = gated([
      intake,
      { id: "S2", title: "Plan", skills: ["qa-tester"], dependsOn: ["S1"], action: "write plan.md", gate: "plan.md exists" },
      { id: "S3", title: "Write tests", skills: [], dependsOn: ["S2"], action: "write the test file", gate: "tests fail" },
    ]);
    expect(validatePlan(plan, SKILLS, REFS).filter((i) => i.message.includes("intake"))).toEqual([]);
  });

  it("ignores 'test' or 'authorisation' that appears only in action text", () => {
    const plan = gated([
      intake,
      { id: "S2", title: "Review the API contract", skills: [], dependsOn: [], action: "check the tests and the authorisation header", gate: "contract reviewed" },
    ]);
    expect(validatePlan(plan, SKILLS, REFS).filter((i) => i.path === "steps[1].dependsOn")).toEqual([]);
  });

  it("does not hold a gate step to another gate step of the same skill", () => {
    const plan = gated([
      intake,
      { id: "S2", title: "Authorisation check", skills: ["qa-tester"], dependsOn: [], action: "confirm the target is owned", gate: "auth.md exists" },
    ]);
    expect(validatePlan(plan, SKILLS, REFS).filter((i) => i.message.includes("intake"))).toEqual([]);
  });

  it("accepts a scan that uses the skill and runs before the intake gate", () => {
    const plan = gated([
      { id: "S1", title: "Repo scan", skills: ["qa-tester"], dependsOn: [], action: "list the files", gate: "scan.md exists" },
      { id: "S2", title: "QA intake & authorisation", skills: ["qa-tester"], dependsOn: ["S1"], action: "confirm owner; write auth.md", gate: "auth.md exists" },
      { id: "S3", title: "Write tests", skills: [], dependsOn: ["S2"], action: "write the test file", gate: "tests fail" },
    ]);
    expect(validatePlan(plan, SKILLS, REFS).filter((i) => i.message.includes("intake"))).toEqual([]);
  });

  it("does not flag a plan with no intake step", () => {
    const plan = basePlan({
      steps: [{ id: "S1", title: "Write tests", skills: [], dependsOn: [], action: "write the test file", gate: "tests fail" }],
    });
    expect(validatePlan(plan, SKILLS, REFS).filter((i) => i.message.includes("intake"))).toEqual([]);
  });
});
