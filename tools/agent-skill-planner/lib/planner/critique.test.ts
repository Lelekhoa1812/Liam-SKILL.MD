import { describe, expect, it } from "vitest";
import { critiqueVerdict, isNoChangeFix, noSkillPlan, unresolvedIssues } from "./pipeline";
import { normalisePlan, validatePlan } from "../plan";
import { knowledge } from "../knowledge";

const critique = (issues: object[], verdict = "revise") => JSON.stringify({ verdict, issues, missingSkills: [], unnecessarySkills: [] });

describe("critique verdict", () => {
  it("ignores issues whose own fix says no change is needed", () => {
    const text = critique([
      { severity: "blocker", area: "loadout", problem: "reference looks missing", fix: "No fix needed - all are valid per the skill's list." },
      { severity: "major", area: "steps", problem: "gate is vague", fix: "No change needed." },
    ]);
    expect(critiqueVerdict(text)).toEqual({ approve: true, blockers: 0, majors: 0 });
  });

  it("still counts a real blocker or major", () => {
    const text = critique([{ severity: "blocker", area: "steps", problem: "step uses a missing script", fix: "Add the run directory to S1." }]);
    expect(critiqueVerdict(text)).toEqual({ approve: false, blockers: 1, majors: 0 });
  });

  it("approves a plan that has only minor issues, so a minor-only revise does not burn a round", () => {
    const text = critique([{ severity: "minor", area: "gates", problem: "wording", fix: "Tighten the wording." }]);
    expect(critiqueVerdict(text).approve).toBe(true);
  });

  it("never approves an unreadable critique", () => {
    expect(critiqueVerdict("not json").approve).toBe(false);
  });

  it("recognises the no-change phrasings and nothing else", () => {
    expect(isNoChangeFix("No fix needed.")).toBe(true);
    expect(isNoChangeFix("Remove the reference from the loadout.")).toBe(false);
    expect(isNoChangeFix(undefined)).toBe(false);
  });
});

describe("no-skill plan", () => {
  it("is a valid plan under the same validator, with an empty loadout", () => {
    const plan = normalisePlan(noSkillPlan([]));
    const knownSkills = new Set(knowledge.skills.map((s) => s.name));
    const knownRefs = new Set(knowledge.skills.flatMap((s) => s.references.map((r) => `${s.name}/${r.path}`)));
    expect(validatePlan(plan, knownSkills, knownRefs)).toEqual([]);
    expect(plan.loadout).toEqual([]);
    expect(plan.confidence).toBe("high");
  });

  it("carries the open questions and lowers confidence when the request is unclear", () => {
    const plan = normalisePlan(noSkillPlan(["Which language is the poem in?"]));
    expect(plan.openQuestions).toEqual(["Which language is the poem in?"]);
    expect(plan.confidence).toBe("medium");
  });
});

describe("unresolved issues", () => {
  it("lists blockers and majors with their fix, and skips minors and no-change items", () => {
    const text = critique([
      { severity: "blocker", area: "steps", problem: "S7 gate skips qa phases", fix: "Run phases 0-7 or document the skip." },
      { severity: "major", area: "loadout", problem: "lean-engineering on a rename", fix: "Remove it from S3." },
      { severity: "minor", area: "gates", problem: "wording", fix: "Tighten it." },
      { severity: "blocker", area: "loadout", problem: "reference missing", fix: "No fix needed." },
    ]);
    const lines = unresolvedIssues(text);
    expect(lines).toHaveLength(2);
    expect(lines[0]).toContain("Unresolved blocker (steps): S7 gate skips qa phases");
    expect(lines[0]).toContain("Suggested fix: Run phases 0-7");
  });

  it("returns nothing for an unreadable critique", () => {
    expect(unresolvedIssues("not json")).toEqual([]);
  });
});
