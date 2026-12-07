import { existsSync, readdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { catalogText, getSkill, knowledge, packBrief, skillNames } from "./knowledge";

describe("skill knowledge bundle", () => {
  it("holds every repository skill with its full SKILL.md text", () => {
    const repoSkills = readdirSync(fileURLToPath(new URL("../../../skills", import.meta.url))).filter((name) =>
      existsSync(fileURLToPath(new URL(`../../../skills/${name}/SKILL.md`, import.meta.url))),
    ).length;
    expect(repoSkills).toBeGreaterThan(0);
    expect(knowledge.skillCount).toBe(repoSkills);
    expect(skillNames()).toHaveLength(repoSkills);
    for (const skill of knowledge.skills) {
      expect(skill.skillMd.length).toBeGreaterThan(100);
      expect(skill.description.length).toBeGreaterThan(20);
    }
  });
  it("gives every skill a stable version identifier", () => {
    expect(knowledge.version).toMatch(/^[0-9a-f]{16}$/);
  });
  it("names reference files relative to the skill folder", () => {
    const qa = getSkill("qa-tester");
    expect(qa).toBeDefined();
    expect(qa!.references.length).toBeGreaterThan(0);
    for (const ref of qa!.references) expect(ref.path.startsWith("references/")).toBe(true);
  });
});

describe("catalogText", () => {
  it("lists every skill once, with its description and reference paths", () => {
    const text = catalogText();
    for (const name of skillNames()) {
      expect(text.split(`### ${name}\n`)).toHaveLength(2);
    }
  });
});

describe("packBrief", () => {
  it("includes SKILL.md for known skills and reports unknown ones", () => {
    const brief = packBrief({ skills: ["qa-tester", "no-such-skill"], budgetTokens: 100_000 });
    expect(brief.included).toContain("qa-tester/SKILL.md");
    expect(brief.omitted).toContain("no-such-skill (unknown skill)");
    expect(brief.text).toContain("SKILL: qa-tester");
  });
  it("never exceeds its token budget", () => {
    const brief = packBrief({ skills: skillNames(), budgetTokens: 5_000 });
    expect(brief.tokens).toBeLessThanOrEqual(5_000);
  });
  it("loads a reference only when it is asked for by path", () => {
    const qa = getSkill("qa-tester")!;
    const ref = qa.references[0];
    const without = packBrief({ skills: ["qa-tester"], budgetTokens: 100_000 });
    const withRef = packBrief({ skills: ["qa-tester"], referenceRequests: [`qa-tester/${ref.path}`], budgetTokens: 100_000 });
    expect(without.text).not.toContain(`REFERENCE: qa-tester/${ref.path}`);
    expect(withRef.text).toContain(`REFERENCE: qa-tester/${ref.path}`);
  });
  it("rejects malformed and missing reference requests", () => {
    const brief = packBrief({ skills: [], referenceRequests: ["no-slash", "qa-tester/missing.md"], budgetTokens: 100_000 });
    expect(brief.omitted).toEqual(["no-slash (malformed reference request)", "qa-tester/missing.md (no such reference)"]);
  });
});
