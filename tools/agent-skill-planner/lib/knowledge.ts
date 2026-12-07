import knowledgeJson from "../src/generated/knowledge.json";
import { estimateTokens } from "./tokens";

export type ReferenceDoc = { path: string; chars: number; text: string };

export type SkillDoc = {
  name: string;
  description: string;
  lines: number;
  skillMd: string;
  references: ReferenceDoc[];
  scripts: string[];
};

export type Knowledge = {
  version: string;
  source: string;
  skillCount: number;
  skills: SkillDoc[];
};

export const knowledge = knowledgeJson as Knowledge;

const byName = new Map(knowledge.skills.map((skill) => [skill.name, skill]));

export function getSkill(name: string): SkillDoc | undefined {
  return byName.get(name);
}

export function skillNames(): string[] {
  return knowledge.skills.map((skill) => skill.name);
}

/** The compact catalogue every Scout sees: name, purpose and the reference files it could load. */
export function catalogText(source: Knowledge = knowledge): string {
  return source.skills
    .map((skill) => {
      const refs = skill.references.map((ref) => `    - ${ref.path}`).join("\n") || "    - (none)";
      return `### ${skill.name}\nDescription: ${skill.description}\nSKILL.md lines: ${skill.lines}\nReference files:\n${refs}`;
    })
    .join("\n\n");
}

/**
 * Packs the full text of the chosen skills into a brief, within a token budget.
 * SKILL.md is always included (clipped per skill if needed). Reference files are added
 * only when explicitly requested as "skill/path", and only while the budget lasts.
 */
export function packBrief(options: {
  skills: readonly string[];
  referenceRequests?: readonly string[];
  budgetTokens: number;
}): { text: string; included: string[]; omitted: string[]; tokens: number } {
  const parts: string[] = [];
  const included: string[] = [];
  const omitted: string[] = [];
  let used = 0;
  const add = (chunk: string, label: string): boolean => {
    const cost = estimateTokens(chunk);
    if (used + cost > options.budgetTokens) {
      omitted.push(label);
      return false;
    }
    parts.push(chunk);
    used += cost;
    included.push(label);
    return true;
  };

  for (const name of options.skills) {
    const skill = byName.get(name);
    if (!skill) {
      omitted.push(`${name} (unknown skill)`);
      continue;
    }
    const header = `\n===== SKILL: ${skill.name} (SKILL.md, ${skill.lines} lines) =====\n`;
    if (!add(header + skill.skillMd, `${skill.name}/SKILL.md`)) {
      // Clip to whatever fits, so a large skill still contributes its opening rules.
      const room = Math.max(0, (options.budgetTokens - used) * 3);
      if (room > 500) {
        const clipped = header + skill.skillMd.slice(0, room) + "\n[clipped to fit the budget]";
        add(clipped, `${skill.name}/SKILL.md (clipped)`);
      }
    }
  }

  for (const request of options.referenceRequests ?? []) {
    const slash = request.indexOf("/");
    if (slash < 0) {
      omitted.push(`${request} (malformed reference request)`);
      continue;
    }
    const skill = byName.get(request.slice(0, slash));
    const ref = skill?.references.find((item) => item.path === request.slice(slash + 1));
    if (!ref) {
      omitted.push(`${request} (no such reference)`);
      continue;
    }
    add(`\n----- REFERENCE: ${request} -----\n${ref.text}`, request);
  }

  return { text: parts.join("\n"), included, omitted, tokens: used };
}
