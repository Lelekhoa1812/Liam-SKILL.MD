// The planner's output contract: a structured plan (JSON) that is validated against the skill
// knowledge, and rendered into the A2A plan format described in skills/ai-dev-skills/a2a-planning.md.

export type LoadStage = "before-start" | "during" | "before-verify" | "after-verify" | "on-demand";

export type LoadRule = {
  /** The skill this rule is about. Must exist in the knowledge bundle. */
  skill: string;
  /** When the agent should read SKILL.md, in plain words, tied to a step or trigger. */
  when: string;
  stage: LoadStage;
  /** Reference files to read at that point, as "skill/path". Must exist. */
  references: string[];
};

export type PlanStep = {
  id: string;
  title: string;
  /** Skills used in this step. */
  skills: string[];
  dependsOn: string[];
  action: string;
  /** Objective evidence that the step is done. */
  gate: string;
};

export type Plan = {
  mission: { build: string[] };
  preserve: string[];
  prohibit: string[];
  /** Ordered skill loadout: what to load, and when. */
  loadout: LoadRule[];
  steps: PlanStep[];
  /** Explicit combination rules, e.g. "qa-tester runs after bugfix-with-failing-test, never before". */
  combinations: { skills: string[]; rule: string }[];
  /** Skills considered and rejected, with the reason. */
  rejected: { skill: string; reason: string }[];
  risks: string[];
  verification: string[];
  confidence: "low" | "medium" | "high";
  openQuestions: string[];
};

export type PlanIssue = { path: string; message: string };

export const LOAD_STAGES: readonly LoadStage[] = ["before-start", "during", "before-verify", "after-verify", "on-demand"];

/** Pull the first JSON object out of a model reply, tolerating code fences and prose around it. */
export function parseJsonReply(text: string): unknown {
  const fenced = /```(?:json)?\s*([\s\S]*?)```/i.exec(text);
  const candidate = fenced ? fenced[1] : text;
  const start = candidate.indexOf("{");
  const end = candidate.lastIndexOf("}");
  if (start < 0 || end <= start) throw new Error("reply contains no JSON object");
  return JSON.parse(candidate.slice(start, end + 1));
}

function asStringArray(value: unknown): string[] {
  return Array.isArray(value) ? value.filter((item): item is string => typeof item === "string" && item.trim().length > 0).map((item) => item.trim()) : [];
}

/** Coerce an arbitrary model JSON value into a Plan shape. Missing parts become empty, never invented. */
export function normalisePlan(raw: unknown): Plan {
  const obj = (raw && typeof raw === "object" ? raw : {}) as Record<string, unknown>;
  const mission = (obj.mission && typeof obj.mission === "object" ? obj.mission : {}) as Record<string, unknown>;
  const loadout = Array.isArray(obj.loadout) ? obj.loadout : [];
  const steps = Array.isArray(obj.steps) ? obj.steps : [];
  const combinations = Array.isArray(obj.combinations) ? obj.combinations : [];
  const rejected = Array.isArray(obj.rejected) ? obj.rejected : [];
  const confidence = obj.confidence === "low" || obj.confidence === "high" ? obj.confidence : "medium";
  return {
    mission: { build: asStringArray(mission.build) },
    preserve: asStringArray(obj.preserve),
    prohibit: asStringArray(obj.prohibit),
    loadout: loadout.map((item) => {
      const r = (item ?? {}) as Record<string, unknown>;
      return {
        skill: typeof r.skill === "string" ? r.skill.trim() : "",
        when: typeof r.when === "string" ? r.when.trim() : "",
        stage: LOAD_STAGES.includes(r.stage as LoadStage) ? (r.stage as LoadStage) : "during",
        references: asStringArray(r.references),
      };
    }),
    steps: steps.map((item) => {
      const r = (item ?? {}) as Record<string, unknown>;
      return {
        id: typeof r.id === "string" ? r.id.trim() : "",
        title: typeof r.title === "string" ? r.title.trim() : "",
        skills: asStringArray(r.skills),
        dependsOn: asStringArray(r.dependsOn ?? r.depends_on),
        action: typeof r.action === "string" ? r.action.trim() : "",
        gate: typeof r.gate === "string" ? r.gate.trim() : "",
      };
    }),
    combinations: combinations.map((item) => {
      const r = (item ?? {}) as Record<string, unknown>;
      return { skills: asStringArray(r.skills), rule: typeof r.rule === "string" ? r.rule.trim() : "" };
    }),
    rejected: rejected.map((item) => {
      const r = (item ?? {}) as Record<string, unknown>;
      return { skill: typeof r.skill === "string" ? r.skill.trim() : "", reason: typeof r.reason === "string" ? r.reason.trim() : "" };
    }),
    risks: asStringArray(obj.risks),
    verification: asStringArray(obj.verification),
    confidence,
    openQuestions: asStringArray(obj.openQuestions ?? obj.open_questions),
  };
}

/**
 * Deterministic checks. A plan that fails these is never returned as final: the planner must repair it.
 * `knownSkills` and `knownReferences` come from the knowledge bundle, so the plan cannot invent skills.
 */
/**
 * Bump this whenever the validation rules in this file change. Cached plans are keyed on it, so a plan
 * checked by older rules is never served after a rule changes.
 */
export const PLANNER_BEHAVIOUR_VERSION = "4";

export function validatePlan(plan: Plan, knownSkills: ReadonlySet<string>, knownReferences: ReadonlySet<string>): PlanIssue[] {
  const issues: PlanIssue[] = [];
  const add = (path: string, message: string) => issues.push({ path, message });

  // A plan that answers without any skill has an empty loadout. Only a step that uses a skill needs one listed.
  if (plan.loadout.length === 0 && plan.steps.some((s) => s.skills.length > 0)) add("loadout", "must name at least one skill to load");
  if (plan.steps.length === 0) add("steps", "must contain at least one step");
  if (plan.mission.build.length === 0) add("mission.build", "must state what is to be built");

  plan.loadout.forEach((rule, i) => {
    if (!knownSkills.has(rule.skill)) add(`loadout[${i}].skill`, `unknown skill "${rule.skill}"`);
    if (!rule.when) add(`loadout[${i}].when`, "must say when to load the skill");
    rule.references.forEach((ref) => {
      if (!knownReferences.has(ref)) add(`loadout[${i}].references`, `unknown reference "${ref}"`);
    });
  });

  const stepIds = new Set<string>();
  plan.steps.forEach((step, i) => {
    if (!step.id) add(`steps[${i}].id`, "step needs an id");
    else if (stepIds.has(step.id)) add(`steps[${i}].id`, `duplicate step id "${step.id}"`);
    stepIds.add(step.id);
    if (!step.title) add(`steps[${i}].title`, "step needs a title");
    if (!step.gate) add(`steps[${i}].gate`, "step needs an objective gate");
    step.skills.forEach((skill) => {
      if (!knownSkills.has(skill)) add(`steps[${i}].skills`, `unknown skill "${skill}"`);
    });
  });

  plan.steps.forEach((step, i) => {
    step.dependsOn.forEach((dep) => {
      if (!stepIds.has(dep)) add(`steps[${i}].dependsOn`, `unknown step "${dep}"`);
      if (dep === step.id) add(`steps[${i}].dependsOn`, "step depends on itself");
    });
  });

  // A skill's intake or authorisation step gates every step that uses that skill, and every step that tests.
  // The check is generic: it looks at what the steps say, not at which skill they name.
  // Only titles count. Action text often mentions "authorisation" or "test" in passing, which made unrelated
  // steps into gates or tests and produced contradictory requirements the repair step could not satisfy.
  const gates = new Map<string, string[]>();
  plan.steps.forEach((step) => {
    if (!GATE_PATTERN.test(step.title)) return;
    step.skills.forEach((skill) => gates.set(skill, [...(gates.get(skill) ?? []), step.id]));
  });
  const ancestors = ancestorMap(plan.steps);
  plan.steps.forEach((step, i) => {
    const gated = new Set<string>();
    if (TEST_PATTERN.test(step.title)) gates.forEach((_, skill) => gated.add(skill));
    step.skills.forEach((skill) => {
      if (gates.has(skill)) gated.add(skill);
    });
    gated.forEach((skill) => {
      // A gate step is not held to other gate steps of the same skill: ordering between several gates is for the skeptic.
      if ((gates.get(skill) ?? []).includes(step.id)) return;
      // A step the gate itself depends on (a scan that runs before the intake) cannot also wait for that gate.
      const missing = (gates.get(skill) ?? []).filter(
        (id) => id !== step.id && !ancestors.get(step.id)?.has(id) && !ancestors.get(id)?.has(step.id),
      );
      if (missing.length > 0) {
        add(`steps[${i}].dependsOn`, `runs before the intake or authorisation of "${skill}" (step ${missing.join(", ")}); depend on it, directly or through another step`);
      }
    });
  });

  plan.combinations.forEach((combo, i) => {
    combo.skills.forEach((skill) => {
      if (!knownSkills.has(skill)) add(`combinations[${i}].skills`, `unknown skill "${skill}"`);
    });
  });

  plan.rejected.forEach((item, i) => {
    if (!knownSkills.has(item.skill)) add(`rejected[${i}].skill`, `unknown skill "${item.skill}"`);
  });

  if (hasCycle(plan.steps)) add("steps", "dependsOn forms a cycle");

  return issues;
}

const GATE_PATTERN = /\b(intake|authori[sz]\w*)\b/i;
const TEST_PATTERN = /\btest\w*/i;

/** For each step, the ids of every step it depends on, directly or through others. Unknown ids are ignored. */
function ancestorMap(steps: readonly PlanStep[]): Map<string, Set<string>> {
  const direct = new Map(steps.map((step) => [step.id, step.dependsOn]));
  const result = new Map<string, Set<string>>();
  const visit = (id: string, path: Set<string>): Set<string> => {
    const known = result.get(id);
    if (known) return known;
    const out = new Set<string>();
    if (path.has(id)) return out; // a cycle is reported separately
    path.add(id);
    for (const dep of direct.get(id) ?? []) {
      out.add(dep);
      visit(dep, path).forEach((x) => out.add(x));
    }
    path.delete(id);
    result.set(id, out);
    return out;
  };
  steps.forEach((step) => visit(step.id, new Set()));
  return result;
}

export function hasCycle(steps: readonly PlanStep[]): boolean {
  const deps = new Map(steps.map((step) => [step.id, step.dependsOn.filter((dep) => dep !== step.id)]));
  const state = new Map<string, 1 | 2>();
  const visit = (id: string): boolean => {
    const mark = state.get(id);
    if (mark === 1) return true;
    if (mark === 2) return false;
    state.set(id, 1);
    for (const dep of deps.get(id) ?? []) if (deps.has(dep) && visit(dep)) return true;
    state.set(id, 2);
    return false;
  };
  for (const id of deps.keys()) if (visit(id)) return true;
  return false;
}

/** Steps grouped into waves: every step in a wave depends only on earlier waves, so a wave can run in parallel. */
export function executionWaves(steps: readonly PlanStep[]): string[][] {
  const done = new Set<string>();
  const waves: string[][] = [];
  let remaining = [...steps];
  while (remaining.length > 0) {
    const ready = remaining.filter((step) => step.dependsOn.every((dep) => done.has(dep) || dep === step.id));
    if (ready.length === 0) break;
    waves.push(ready.map((step) => step.id));
    for (const step of ready) done.add(step.id);
    remaining = remaining.filter((step) => !done.has(step.id));
  }
  return waves;
}

/** Render the plan in the A2A plan format used by ai-dev-skills/a2a-planning.md. */
export function renderA2aPlan(plan: Plan, meta: { knowledgeVersion: string; sessionId: string }): string {
  const list = (items: readonly string[], indent = "  ") => (items.length ? items.map((item) => `${indent}- ${item}`).join("\n") : `${indent}[]`);
  const waves = executionWaves(plan.steps);
  const lines: string[] = [];
  lines.push("```yaml");
  lines.push("mission:");
  lines.push("  build:");
  lines.push(list(plan.mission.build, "    "));
  lines.push("preserve:");
  lines.push(list(plan.preserve, "  "));
  lines.push("prohibit:");
  lines.push(list(plan.prohibit, "  "));
  lines.push("```");
  lines.push("");
  lines.push(`_Session ${meta.sessionId} · skill knowledge ${meta.knowledgeVersion} · confidence ${plan.confidence}_`);
  lines.push("");
  lines.push("### 0. Execution directive");
  lines.push("Load the skills in the order given in section 1. Follow the steps in section 2 by wave. Do not start a step until every dependency's gate is met.");
  lines.push("");
  lines.push("### 1. Skill loadout (ordered)");
  plan.loadout.forEach((rule, i) => {
    lines.push(`${i + 1}. **${rule.skill}** · stage \`${rule.stage}\``);
    lines.push(`   - Load when: ${rule.when}`);
    if (rule.references.length) lines.push(`   - Read references: ${rule.references.map((r) => `\`${r}\``).join(", ")}`);
  });
  lines.push("");
  lines.push("### 2. Step plan (DAG)");
  waves.forEach((wave, w) => {
    lines.push(`**Wave ${w + 1}** (parallel): ${wave.join(", ")}`);
  });
  lines.push("");
  plan.steps.forEach((step) => {
    lines.push(`- **${step.id} · ${step.title}**`);
    lines.push(`  - Skills: ${step.skills.length ? step.skills.map((s) => `\`${s}\``).join(", ") : "none"}`);
    lines.push(`  - Depends on: ${step.dependsOn.length ? step.dependsOn.join(", ") : "none"}`);
    lines.push(`  - Action: ${step.action}`);
    lines.push(`  - Gate: ${step.gate}`);
  });
  lines.push("");
  lines.push("### 3. Combination rules");
  lines.push(plan.combinations.length ? plan.combinations.map((c) => `- ${c.skills.map((s) => `\`${s}\``).join(" + ")}: ${c.rule}`).join("\n") : "- none");
  lines.push("");
  lines.push("### 4. Verification");
  lines.push(list(plan.verification, ""));
  lines.push("");
  lines.push("### 5. Rejected skills");
  lines.push(plan.rejected.length ? plan.rejected.map((r) => `- \`${r.skill}\`: ${r.reason}`).join("\n") : "- none");
  lines.push("");
  lines.push("### 6. Risks and open questions");
  lines.push(list([...plan.risks, ...plan.openQuestions.map((q) => `Open: ${q}`)], ""));
  return lines.join("\n");
}
