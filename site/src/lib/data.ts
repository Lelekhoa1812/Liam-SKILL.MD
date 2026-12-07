import data from "@/generated/skills.json";
import { explainers, type Explainer } from "@/content/explainers";

export type OutlineItem = { level: number; title: string };
export type RefFile = { path: string; title: string; summary: string | null };

export type Skill = {
  name: string;
  description: string;
  lines: number;
  outline: OutlineItem[];
  references: RefFile[];
  assets: string[];
  scripts: string[];
  source: string;
  does: string;
  when: string;
  category: string;
};

type Data = {
  generatedFrom: string;
  totals: { skills: number; groups: number; references: number; assets: number; scripts: number };
  categories: { name: string; skills: string[] }[];
  skills: Record<string, Skill>;
};

const d = data as unknown as Data;

export const totals = d.totals;
export const categories = d.categories;

export function allSkills(): Skill[] {
  return categories.flatMap((c) => c.skills.map((n) => d.skills[n]));
}

export function getSkill(name: string): Skill | undefined {
  return d.skills[name];
}

export function skillNames(): string[] {
  return allSkills().map((s) => s.name);
}

export function getExplainer(name: string): Explainer | undefined {
  return explainers[name];
}

export function explainedSkills(): string[] {
  return Object.keys(explainers);
}
